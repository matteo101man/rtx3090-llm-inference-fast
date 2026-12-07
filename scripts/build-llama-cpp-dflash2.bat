@echo off
setlocal
rem ============================================================================
rem Build llama.cpp (commit ee467158) for NVIDIA RTX 3090 (sm_86) on Windows
rem Requirements: Visual Studio 2022 Build Tools, CUDA Toolkit 12.x, CMake, Ninja
rem ============================================================================

if "%AIMODELS_ROOT%"=="" set "AIMODELS_ROOT=F:\AIModels"
set "SRC_DIR=%AIMODELS_ROOT%\src\llama-cpp-dflash2"
set "OUT_DIR=%AIMODELS_ROOT%\engines\llama-cpp-dflash2"
set "COMMIT=ee467158"

if not exist "%SRC_DIR%" (
  git clone https://github.com/ggml-org/llama.cpp.git "%SRC_DIR%"
)
pushd "%SRC_DIR%"
git fetch origin
git checkout %COMMIT%
popd

set "VSWHERE=%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe"
for /f "usebackq tokens=*" %%i in (`"%VSWHERE%" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do (
  set "VS_PATH=%%i"
)

if "%VS_PATH%"=="" (
  echo [ERROR] Visual Studio C++ Build Tools not found.
  exit /b 1
)

call "%VS_PATH%\VC\Auxiliary\Build\vcvars64.bat"

cmake -S "%SRC_DIR%" -B "%SRC_DIR%\build" -G Ninja ^
  -DCMAKE_BUILD_TYPE=Release ^
  -DGGML_CUDA=ON ^
  -DCMAKE_CUDA_ARCHITECTURES=86 ^
  -DGGML_CUDA_FA_ALL_QUANTS=ON ^
  -DLLAMA_BUILD_TESTS=OFF ^
  -DLLAMA_BUILD_EXAMPLES=OFF ^
  -DLLAMA_BUILD_SERVER=ON

if errorlevel 1 exit /b 1

cmake --build "%SRC_DIR%\build" --target llama-server llama-bench -j 16
if errorlevel 1 exit /b 1

if not exist "%OUT_DIR%" mkdir "%OUT_DIR%"
copy /y "%SRC_DIR%\build\bin\*.exe" "%OUT_DIR%\" >nul
copy /y "%SRC_DIR%\build\bin\*.dll" "%OUT_DIR%\" >nul

echo [DONE] Installed llama-server.exe and DLLs into %OUT_DIR%
"%OUT_DIR%\llama-server.exe" --version
