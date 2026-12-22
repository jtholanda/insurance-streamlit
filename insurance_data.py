"""Leitura e gravação dos registros do arquivo insurance.csv."""

from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Lock
from uuid import uuid4

import pandas as pd


DATA_PATH = Path(__file__).with_name("insurance.csv")
FIELDS = ["age", "sex", "bmi", "children", "smoker", "region", "charges"]
CSV_LOCK = Lock()


def load_records():
    records = pd.read_csv(DATA_PATH, dtype={"id": str}, float_precision="round_trip")
    missing = set(FIELDS + ["id"]) - set(records.columns)
    if missing:
        raise ValueError(f"Colunas ausentes no CSV: {', '.join(sorted(missing))}.")
    if records["id"].isna().any() or records["id"].duplicated().any():
        raise ValueError("Cada registro precisa ter um identificador único no CSV.")
    return records


def write_records(records):
    with NamedTemporaryFile(dir=DATA_PATH.parent, suffix=".tmp", delete=False) as file:
        temp_path = Path(file.name)

    try:
        records.to_csv(temp_path, index=False)
        temp_path.replace(DATA_PATH)
    finally:
        temp_path.unlink(missing_ok=True)


def add_record(values):
    record_id = str(uuid4())
    with CSV_LOCK:
        records = load_records()
        records.loc[len(records)] = {"id": record_id, **values}
        write_records(records)
    return record_id


def change_record(original, values=None):
    """Edita ou exclui a linha, desde que ela ainda corresponda à seleção."""
    with CSV_LOCK:
        records = load_records()
        selected = records.loc[records["id"].eq(original["id"])]
        if selected.empty:
            raise ValueError("Este registro já foi excluído. Atualize a consulta.")
        if not selected.iloc[0][FIELDS].equals(original[FIELDS]):
            raise ValueError("Este registro foi alterado em outra sessão. Atualize a consulta.")

        row_index = selected.index[0]
        if values is None:
            records = records.drop(index=row_index)
        else:
            for field in FIELDS:
                records.at[row_index, field] = values[field]
        write_records(records)
