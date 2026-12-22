# Insurance Analytics

Aplicativo local para analisar e gerenciar os registros de `insurance.csv` com Streamlit, pandas e Plotly.

## Executar no Windows

No PowerShell, dentro da pasta do projeto, execute os comandos abaixo.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

O aplicativo abre em [localhost:8501](http://localhost:8501) quando a porta padrão está disponível.

## Telas

- **Dashboard** oferece indicadores e gráficos interativos que respondem aos filtros de perfil na barra lateral.
- **Cadastro** cria um registro e gera seu identificador automaticamente.
- **Consulta** permite filtrar por perfil, buscar por ID e selecionar uma linha na tabela. **Editar** abre o formulário preenchido e **Excluir** pede confirmação antes de remover a linha.

As alterações são gravadas em `insurance.csv`. Os valores de despesas usam a unidade do arquivo de origem.
