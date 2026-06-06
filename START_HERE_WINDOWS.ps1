Set-Location -LiteralPath $PSScriptRoot
$python = if (Get-Command py -ErrorAction SilentlyContinue) { "py" } else { "python" }
& $python -m pip install -r requirements.txt
& $python -m streamlit run streamlit_app.py
