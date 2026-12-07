@echo off
setlocal
rem ============================================================================
rem Inkling-2-Mini-Unbound v3.1 (Q4_K_M + Vision + DFlash2) via llama-cpp-dflash2
rem Set AIMODELS_ROOT to override the default F:\AIModels folder.
rem ============================================================================

if "%AIMODELS_ROOT%"=="" set "AIMODELS_ROOT=F:\AIModels"
set "LLAMA_DIR=%AIMODELS_ROOT%\engines\llama-cpp-dflash2"
set "MODEL=%AIMODELS_ROOT%\models\inkling-2-mini-unbound\Inkling-2-Mini-Unbound-v3.1-Q4_K_M.gguf"
set "MMPROJ=%AIMODELS_ROOT%\models\inkling-2-mini-unbound\mmproj-Inkling-2-Mini-Q8_0.gguf"
set "DFLASH2_DRAFT=%AIMODELS_ROOT%\models\inkling-2-mini-unbound\Inkling-2-Mini-DFlash2-Draft-Q4_K_M.gguf"

if "%HOST%"=="" set "HOST=127.0.0.1"
if "%PORT%"=="" set "PORT=8088"
if "%CTX%"=="" set "CTX=131072"
if "%KV_TYPE%"=="" set "KV_TYPE=q8_0"
if "%TEMP_VAL%"=="" set "TEMP_VAL=0.6"

set "GGML_CUDA_GRAPH_OPT=1"

if not exist "%LLAMA_DIR%\llama-server.exe" (
  echo [ERROR] llama-server.exe not found in %LLAMA_DIR%
  exit /b 1
)
if not exist "%MODEL%" (
  echo [ERROR] Model file not found: %MODEL%
  exit /b 1
)

set "SPEC_ARGS="
if exist "%DFLASH2_DRAFT%" (
  set "SPEC_ARGS=--spec-draft-model "%DFLASH2_DRAFT%" --spec-type draft-dflash2 --spec-draft-n-max 7 --spec-draft-n-min 0"
  echo [DFlash2] Draft model found. Lossless DFlash2 drafting is active.
)

echo Starting Inkling-2-Mini-Unbound v3.1 at http://%HOST%:%PORT% ...
echo Context: %CTX% tokens ^| KV: %KV_TYPE% ^| Temp: %TEMP_VAL%

"%LLAMA_DIR%\llama-server.exe" ^
  -m "%MODEL%" ^
  --mmproj "%MMPROJ%" ^
  --alias "inkling-2-mini-unbound-v3.1" ^
  --host %HOST% ^
  --port %PORT% ^
  -ngl 99 ^
  -fa on ^
  -ctk %KV_TYPE% -ctv %KV_TYPE% ^
  -c %CTX% ^
  -b 512 -ub 512 ^
  %SPEC_ARGS% ^
  --jinja ^
  --temp %TEMP_VAL% ^
  --top-p 1.0 ^
  --parallel 1 ^
  --metrics
