from hashlib import sha256

import plotly.express as px
import streamlit as st

from insurance_data import add_record, change_record, load_records


st.set_page_config(page_title="Insurance Analytics", page_icon=":material/monitoring:", layout="wide")

REGIONS = {
    "northeast": "Nordeste",
    "northwest": "Noroeste",
    "southeast": "Sudeste",
    "southwest": "Sudoeste",
}
SEXES = {"female": "Feminino", "male": "Masculino"}
SMOKER = {"no": "Não", "yes": "Sim"}
LABELS = {
    "age": "Idade",
    "sex": "Sexo",
    "bmi": "IMC",
    "children": "Filhos",
    "smoker": "Fumante",
    "region": "Região",
    "charges": "Despesas",
    "id": "ID",
}
SMOKER_COLORS = {"Não": "#2874b8", "Sim": "#d26a40"}


def format_number(value, decimals=0):
    return f"{value:,.{decimals}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def display_records(records):
    return records.assign(
        region=records["region"].replace(REGIONS),
        sex=records["sex"].replace(SEXES),
        smoker=records["smoker"].replace(SMOKER),
    ).rename(columns=LABELS)


def filter_records(records, page):
    st.sidebar.divider()
    st.sidebar.subheader("Filtros")
    regions = st.sidebar.multiselect(
        "Região", list(REGIONS), format_func=REGIONS.get, placeholder="Todas as regiões",
        key=f"{page}_regions",
    )
    smoker = st.sidebar.selectbox(
        "Fumante", list(SMOKER), index=None, format_func=SMOKER.get,
        placeholder="Todos os perfis", key=f"{page}_smoker",
    )
    sex = st.sidebar.selectbox(
        "Sexo", list(SEXES), index=None, format_func=SEXES.get,
        placeholder="Todos os perfis", key=f"{page}_sex",
    )

    filtered = records
    if not records.empty:
        min_age, max_age = int(records["age"].min()), int(records["age"].max())
        if min_age < max_age:
            lower_age, upper_age = st.sidebar.slider(
                "Faixa etária", min_age, max_age, (min_age, max_age),
                key=f"{page}_age_{min_age}_{max_age}",
            )
            filtered = filtered.loc[filtered["age"].between(lower_age, upper_age)]
    if regions:
        filtered = filtered.loc[filtered["region"].isin(regions)]
    if smoker is not None:
        filtered = filtered.loc[filtered["smoker"].eq(smoker)]
    if sex is not None:
        filtered = filtered.loc[filtered["sex"].eq(sex)]
    return filtered


def show_chart(title, figure, *, alt, x_format=None, y_format=None):
    with st.container(border=True):
        st.subheader(title)
        figure.update_layout(
            height=315,
            margin=dict(l=8, r=12, b=8, t=12),
            separators=",.",
            legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
        )
        figure.update_xaxes(tickformat=x_format, automargin=True)
        figure.update_yaxes(tickformat=y_format, automargin=True)
        st.plotly_chart(figure, alt=alt, config={"displaylogo": False, "scrollZoom": False})


def dashboard(records):
    st.title("Visão geral do seguro", anchor=False)
    filtered = filter_records(records, "dashboard")
    if filtered.empty:
        st.info("Nenhum registro para analisar com os filtros atuais.")
        return

    # Detecta um máximo isolado sem cortar a cauda usual de despesas altas.
    largest = filtered["charges"].nlargest(2)
    if len(largest) == 2 and 0 < largest.iloc[1] < largest.iloc[0] / 100:
        include = st.toggle(
            f"Incluir a despesa extrema de {format_number(largest.iloc[0], 2)} na análise",
            key="include_max",
            help="O maior valor supera em mais de 100 vezes o segundo maior. "
                 "A opção afeta todos os indicadores e gráficos.",
        )
        if not include:
            filtered = filtered.drop(index=largest.index[0])

    st.caption(f"{format_number(len(filtered))} de {format_number(len(records))} registros na análise "
               "· Despesas na unidade do CSV")
    data = display_records(filtered)
    costs = data["Despesas"]
    metrics = {
        "Segurados": format_number(len(data)),
        "Despesa mediana": format_number(costs.median(), 2),
        "Despesa média": format_number(costs.mean(), 2),
        "IMC médio": format_number(data["IMC"].mean(), 1),
        "Fumantes": f"{format_number(data['Fumante'].eq('Sim').mean() * 100, 1)}%",
    }
    for column, (label, value) in zip(st.columns(len(metrics)), metrics.items()):
        column.metric(label, value, border=True)

    left, right = st.columns(2)
    with left:
        variable = st.segmented_control(
            "Relacionar despesas com", ["Idade", "IMC"], default="Idade",
            required=True, key="expense_axis",
        )
        scatter = px.scatter(
            data, x=variable, y="Despesas", color="Fumante", symbol="Fumante",
            color_discrete_map=SMOKER_COLORS, category_orders={"Fumante": ["Não", "Sim"]},
            hover_data={"Idade": True, "IMC": ":.2f", "Região": True, "Despesas": ":,.2f"},
            opacity=0.6, render_mode="svg",
        )
        scatter.update_traces(marker_size=7)
        show_chart(f"Despesas por {variable.lower() if variable == 'Idade' else variable}", scatter,
                   alt=f"Cada ponto relaciona {variable} e despesa de um segurado, por tabagismo.",
                   y_format=",.0f")
    with right:
        group = st.segmented_control(
            "Comparar grupos por", ["Tabagismo", "Sexo", "Filhos", "Região"],
            default="Tabagismo", required=True, key="expense_group",
        )
        field = "Fumante" if group == "Tabagismo" else group
        groups = data.groupby(field)["Despesas"].agg(["median", "size"])
        labels = {value: f"{value}<br>n={count}" for value, count in groups["size"].items()}
        boxes = px.box(
            data, x=field, y="Despesas", points="outliers",
            color=field if field == "Fumante" else None,
            color_discrete_map=SMOKER_COLORS, color_discrete_sequence=["#136C70"],
            category_orders={field: list(groups.index)},
        )
        boxes.update_layout(showlegend=False)
        boxes.update_xaxes(type="category", tickvals=list(labels), ticktext=list(labels.values()))
        summary = ", ".join(f"{key} ({format_number(value, 2)})" for key, value in groups["median"].items())
        show_chart(f"Despesas por {group.lower()}", boxes,
                   alt=f"Medianas por {group.lower()} em cada grupo — {summary}.", y_format=",.0f")
        st.caption("A linha na caixa indica a mediana. A caixa reúne os 50% centrais das despesas. "
                   "O número de registros aparece abaixo de cada grupo.")

    left, right = st.columns(2)
    with left:
        distribution = px.histogram(data, x="Despesas", nbins=30, color_discrete_sequence=["#2874b8"])
        distribution.update_layout(bargap=0.04)
        distribution.update_yaxes(title="Segurados")
        distribution.add_vline(x=costs.median(), line_dash="dash", line_color="#933C16",
                               annotation_text="Mediana", annotation_position="top right")
        show_chart("Distribuição das despesas", distribution,
                   alt=f"Segurados por faixa de despesa. Mediana de {format_number(costs.median(), 2)}.",
                   x_format=",.0f")
    with right:
        regions = (data.groupby("Região")["Despesas"].agg(Mediana="median", Segurados="size")
                   .sort_values("Mediana").reset_index())
        bars = px.bar(
            regions, x="Mediana", y="Região", orientation="h", color_discrete_sequence=["#136C70"],
            text=[format_number(value) for value in regions["Mediana"]],
            hover_data={"Mediana": ":,.2f", "Segurados": True},
        )
        bars.update_traces(textposition="outside", cliponaxis=False)
        bars.update_xaxes(range=[0, max(1, regions["Mediana"].max() * 1.35)], title="Despesas")
        bars.update_yaxes(title=None)
        show_chart("Despesa mediana por região", bars,
                   alt="Medianas regionais em ordem decrescente, começando por " + regions.iloc[-1]["Região"],
                   x_format=",.0f")


def record_form(original=None):
    editing = original is not None
    current = original.to_dict() if editing else {}
    form_key = f"edit_{current['id']}" if editing else f"new_{st.session_state.get('form_revision', 0)}"
    with st.form(form_key):
        left, right = st.columns(2)
        age = left.number_input("Idade", min_value=0, step=1, value=current.get("age"), placeholder="Anos")
        sex = right.selectbox(
            "Sexo", list(SEXES), index=list(SEXES).index(current["sex"]) if editing else None,
            format_func=SEXES.get, placeholder="Selecione",
        )
        bmi = left.number_input(
            "IMC", min_value=0.001, step=0.01, value=current.get("bmi"), format="%.3f",
            placeholder="Ex.: 25,500",
        )
        children = right.number_input("Filhos", min_value=0, step=1, value=current.get("children", 0))
        smoker = left.selectbox(
            "Fumante", list(SMOKER), index=list(SMOKER).index(current["smoker"]) if editing else None,
            format_func=SMOKER.get, placeholder="Selecione",
        )
        region = right.selectbox(
            "Região", list(REGIONS), index=list(REGIONS).index(current["region"]) if editing else None,
            format_func=REGIONS.get, placeholder="Selecione",
        )
        charges = left.number_input(
            "Despesas", min_value=0.0, step=0.01, value=current.get("charges"), format="%.5f",
            placeholder="Na unidade do CSV",
        )
        submitted = st.form_submit_button(
            "Salvar alterações" if editing else "Cadastrar registro", type="primary", icon=":material/save:",
        )

    if not submitted:
        return None
    values = dict(age=age, sex=sex, bmi=bmi, children=children, smoker=smoker, region=region, charges=charges)
    if any(value is None for value in values.values()):
        st.warning("Preencha todos os campos para salvar o registro.")
        return None
    return values


def registration():
    st.title("Novo registro", anchor=False)
    st.caption("Cadastre um segurado na base insurance.csv.")
    if record_id := st.session_state.pop("new_record_id", None):
        st.success(f"Registro cadastrado com sucesso. ID: {record_id}")
    if (values := record_form()) is not None:
        try:
            st.session_state["new_record_id"] = add_record(values)
        except (OSError, ValueError) as error:
            st.error(f"Não foi possível cadastrar o registro. {error}")
        else:
            st.session_state["form_revision"] = st.session_state.get("form_revision", 0) + 1
            st.rerun()


def save_change(original, values=None):
    try:
        change_record(original, values)
    except (OSError, ValueError) as error:
        st.error(f"Não foi possível gravar a alteração. {error}")
    else:
        st.session_state["consultation_notice"] = (
            "Registro excluído com sucesso." if values is None else "Registro atualizado com sucesso."
        )
        st.session_state["table_revision"] = st.session_state.get("table_revision", 0) + 1
        st.rerun()


@st.dialog("Editar registro", width="medium")
def edit_dialog(original):
    st.caption(f"ID: {original['id']}")
    if (values := record_form(original)) is not None:
        save_change(original, values)


@st.dialog("Excluir registro")
def delete_dialog(original):
    st.warning("Confirme a exclusão permanente deste registro do arquivo insurance.csv.")
    st.caption(f"ID: {original['id']}")
    cancel, confirm = st.columns(2)
    if cancel.button("Cancelar", width="stretch"):
        st.rerun()
    if confirm.button("Confirmar exclusão", type="primary", width="stretch"):
        save_change(original)


def consultation(records):
    st.title("Consultar registros", anchor=False)
    st.caption("Selecione uma linha da tabela para editar ou excluir o registro.")
    if notice := st.session_state.pop("consultation_notice", None):
        st.success(notice)

    filtered = filter_records(records, "consultation")
    search = st.text_input("Buscar por ID", key="search_id", placeholder="Digite o ID completo ou parte dele").strip()
    if search:
        filtered = filtered.loc[filtered["id"].str.contains(search, case=False, regex=False)]

    st.caption(f"{format_number(len(filtered))} de {format_number(len(records))} registros")
    if filtered.empty:
        st.info("Nenhum registro corresponde à consulta.")
        return

    table = display_records(filtered)[list(LABELS.values())]
    selection_key = sha256("\n".join(filtered["id"]).encode()).hexdigest()[:16]
    event = st.dataframe(
        table, key=f"records_{selection_key}_{st.session_state.get('table_revision', 0)}",
        on_select="rerun", selection_mode="single-row", hide_index=True, height=460,
        alt="Registros encontrados. Selecione uma linha para editar ou excluir o registro.",
        column_config={
            "Idade": st.column_config.NumberColumn(format="%d"),
            "IMC": st.column_config.NumberColumn(format="localized", step=0.001),
            "Despesas": st.column_config.NumberColumn(format="localized", step=0.01),
            "ID": st.column_config.TextColumn(width="large"),
        },
    )
    selected_row = filtered.iloc[event.selection.rows[0]] if event.selection.rows else None
    edit_col, delete_col, details = st.columns([1, 1, 5])
    if edit_col.button(
        "Editar", icon=":material/edit:", type="primary", disabled=selected_row is None, width="stretch",
    ):
        edit_dialog(selected_row)
    if delete_col.button(
        "Excluir", icon=":material/delete:", disabled=selected_row is None, width="stretch",
    ):
        delete_dialog(selected_row)
    if selected_row is not None:
        details.caption(f"Registro selecionado · {selected_row['id']}")


def main():
    st.title("Insurance — Sistema de Análise de Dados")
    st.sidebar.markdown("## Insurance Analytics")
    page = st.sidebar.radio("Navegação", ["Dashboard", "Cadastro", "Consulta"], key="page")

    try:
        records = load_records()
    except (OSError, ValueError) as error:
        st.error(f"Não foi possível ler o arquivo insurance.csv. {error}")
        st.stop()

    if page == "Dashboard":
        dashboard(records)
    elif page == "Cadastro":
        registration()
    else:
        consultation(records)


main()
