@echo off
title Launcher Quant Terminal
chcp 65001 >nul
if exist ".venv\Scripts\activate.bat" call .venv\Scripts\activate.bat

:MENU
cls
echo ============================================================
echo 🚀 QUANT TRADING TERMINAL - LAUNCHER COMPLETO
echo ============================================================
echo.
echo Escolha uma opcao:
echo.
echo [1] Rodar Pipeline 3x + Iniciar Terminal Completo
echo [2] Iniciar Terminal Completo (pular pipeline)
echo [3] Rodar Pipeline 3x (apenas pipeline)
echo [4] Parar APENAS win_abertura_sniper.py
echo [5] Parar TODOS os servicos do Terminal
echo [6] Sair
echo.
choice /c 123456 /n /m "Digite a opcao desejada: "

if errorlevel 6 goto SAIR
if errorlevel 5 goto PARAR_TUDO
if errorlevel 4 goto PARAR_SNIPER
if errorlevel 3 goto RODAR_PIPELINE
if errorlevel 2 goto INICIAR_TERMINAL
if errorlevel 1 goto RODAR_TUDO

:: ============================================================
:: OPÇÃO 1: RODAR PIPELINE 3x + INICIAR TERMINAL
:: ============================================================
:RODAR_TUDO
echo.
echo ============================================================
echo 📦 RODANDO PIPELINE 3 VEZES (ROTACAO TEMPORAL)
echo ============================================================

for /l %%i in (1,1,3) do (
    echo.
    echo [%%i/3] Executando main_pipeline.py...
    echo ------------------------------------------------------------
    python main_pipeline.py
    if errorlevel 1 (
        echo ❌ ERRO na execucao %%i!
        echo Pressione qualquer tecla para voltar ao menu...
        pause >nul
        goto MENU
    )
    echo ✅ Execucao %%i concluida!
    if %%i lss 3 (
        echo Aguardando 2 segundos...
        timeout /t 2 /nobreak >nul
    )
)

echo.
echo ============================================================
echo 📈 GERANDO ANALISE DE TENDENCIA (10m - 5m - 0m)
echo ============================================================
python MapearTendencia15Min.py
if errorlevel 1 (
    echo ⚠️ Atencao: Erro ao gerar analise de tendencia!
    echo Continuando mesmo assim...
    timeout /t 2 /nobreak >nul
)

echo.
echo ============================================================
echo 📊 GERANDO RESULTADO OPERACIONAL
echo ============================================================
python Gerar_Resultado_Operacional_Abertura.py
if errorlevel 1 (
    echo ⚠️ Atencao: Erro ao gerar resultado operacional!
    echo Continuando mesmo assim...
    timeout /t 2 /nobreak >nul
)

:: ============================================================
:: OPÇÃO 2: INICIAR TERMINAL COMPLETO
:: ============================================================
:INICIAR_TERMINAL
echo.
echo ============================================================
echo 🚀 INICIANDO QUANT TRADING TERMINAL
echo ============================================================

:: 1. Inicia o Agendador Sincronizado (alimenta os JSONs)
echo ⏰ Iniciando Agendador Background...
start "1. Agendador Background" cmd /k "call .venv\Scripts\activate.bat && python Agendador.py"
timeout /t 3 /nobreak >nul

:: 2. Inicia o Sniper de Abertura (monitora leilao / status_leilao_win.json)
echo 🎯 Iniciando Sniper de Abertura...
start "2. Sniper Abertura WIN" cmd /k "call .venv\Scripts\activate.bat && python win_abertura_sniper.py"
timeout /t 2 /nobreak >nul

:: 3. Inicia o Motor WINFUT (gera sinais em Sinais_Log.jsonl)
echo ⚙️ Iniciando Motor WINFUT...
start "3. Motor WINFUT Engine" cmd /k "call .venv\Scripts\activate.bat && python winfut_engine.py"
timeout /t 2 /nobreak >nul

:: 4. Inicia a Interface Streamlit
echo 📱 Iniciando Interface Streamlit...
start "4. Interface Streamlit" cmd /k "call .venv\Scripts\activate.bat && python -m streamlit run app_home.py"

echo.
echo ============================================================
echo ✅ TODOS OS SERVICOS INICIADOS COM SUCESSO!
echo ============================================================
echo.
echo ⏰ Agendador:      Executando em background
echo 🎯 Sniper WIN:     Monitorando leilao e abertura
echo ⚙️ Motor WINFUT:   Analisando sinais em tempo real
echo 📱 Interface:      http://localhost:8501
echo.
pause
goto MENU

:: ============================================================
:: OPÇÃO 3: APENAS RODAR PIPELINE 3x
:: ============================================================
:RODAR_PIPELINE
echo.
echo ============================================================
echo 📦 RODANDO PIPELINE 3 VEZES (ROTACAO TEMPORAL)
echo ============================================================

for /l %%i in (1,1,3) do (
    echo.
    echo [%%i/3] Executando main_pipeline.py...
    echo ------------------------------------------------------------
    python main_pipeline.py
    if errorlevel 1 (
        echo ❌ ERRO na execucao %%i!
        echo Pressione qualquer tecla para voltar ao menu...
        pause >nul
        goto MENU
    )
    echo ✅ Execucao %%i concluida!
    if %%i lss 3 (
        echo Aguardando 2 segundos...
        timeout /t 2 /nobreak >nul
    )
)

echo.
echo ============================================================
echo 📈 GERANDO ANALISE DE TENDENCIA
echo ============================================================
python MapearTendencia15Min.py
if errorlevel 1 (
    echo ⚠️ Erro ao gerar analise de tendencia!
)

echo.
echo ============================================================
echo 📊 GERANDO RESULTADO OPERACIONAL
echo ============================================================
python Gerar_Resultado_Operacional_Abertura.py
if errorlevel 1 (
    echo ⚠️ Erro ao gerar resultado operacional!
)

echo.
echo ============================================================
echo ✅ PIPELINE 3x FINALIZADA COM SUCESSO!
echo ============================================================
echo.
pause
goto MENU

:: ============================================================
:: OPÇÃO 4: PARAR APENAS win_abertura_sniper.py
:: ============================================================
:PARAR_SNIPER
echo.
echo ============================================================
echo 🛑 ENCERRANDO SNIPER DE ABERTURA (win_abertura_sniper.py)
echo ============================================================
powershell -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*win_abertura_sniper.py*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"
taskkill /FI "WINDOWTITLE eq 2. Sniper Abertura WIN*" /T /F >nul 2>&1
echo ✅ win_abertura_sniper.py encerrado com sucesso!
echo.
pause
goto MENU

:: ============================================================
:: OPÇÃO 5: PARAR TODOS OS SERVIÇOS DO TERMINAL
:: ============================================================
:PARAR_TUDO
echo.
echo ============================================================
echo 🛑 ENCERRANDO TODOS OS SERVICOS DO QUANT TERMINAL
echo ============================================================

echo Fechando processos Python do projeto...
powershell -NoProfile -Command "$scripts = @('Agendador.py','win_abertura_sniper.py','winfut_engine.py','Coletor.py','Coletor_MT5_v2_2.py','main_pipeline.py','app_home.py'); Get-CimInstance Win32_Process | Where-Object { $cmd = $_.CommandLine; $cmd -and ($scripts | Where-Object { $cmd -like \"*$_*\" }) } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"

echo Fechando janelas do terminal...
taskkill /FI "WINDOWTITLE eq 1. Agendador Background*" /T /F >nul 2>&1
taskkill /FI "WINDOWTITLE eq 2. Sniper Abertura WIN*" /T /F >nul 2>&1
taskkill /FI "WINDOWTITLE eq 3. Motor WINFUT Engine*" /T /F >nul 2>&1
taskkill /FI "WINDOWTITLE eq 4. Interface Streamlit*" /T /F >nul 2>&1

echo.
echo ✅ Todos os servicos e janelas foram encerrados!
echo.
pause
goto MENU

:: ============================================================
:: OPÇÃO 6: SAIR
:: ============================================================
:SAIR
exit
