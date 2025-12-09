@echo off
REM generate_ssl_certs_docker.bat - Generate SSL certificates using Docker (no OpenSSL install needed)

echo ======================================================================
echo Generating SSL certificates using Docker...
echo ======================================================================
echo.

REM Check if Docker is available
where docker >nul 2>nul
if %ERRORLEVEL% NEQ 0 (
    echo ERROR: Docker not found!
    echo Please make sure Docker Desktop is running.
    pause
    exit /b 1
)

echo Creating directories if they don't exist...
if not exist services\vision-service mkdir services\vision-service
if not exist services\llm-service mkdir services\llm-service

echo.
echo Generating Vision Service SSL certificates...
docker run --rm -v "%cd%\services\vision-service:/certs" alpine/openssl req -x509 -newkey rsa:4096 -nodes -out /certs/cert.pem -keyout /certs/key.pem -days 365 -subj "/C=GB/ST=London/L=London/O=KCL/OU=CCA/CN=vision-service"

if %ERRORLEVEL% EQU 0 (
    echo [32mSUCCESS[0m - Vision Service certificates generated!
) else (
    echo [31mERROR[0m - Failed to generate Vision Service certificates
    pause
    exit /b 1
)

echo.
echo Generating LLM Service SSL certificates...
docker run --rm -v "%cd%\services\llm-service:/certs" alpine/openssl req -x509 -newkey rsa:4096 -nodes -out /certs/cert.pem -keyout /certs/key.pem -days 365 -subj "/C=GB/ST=London/L=London/O=KCL/OU=CCA/CN=llm-service"

if %ERRORLEVEL% EQU 0 (
    echo [32mSUCCESS[0m - LLM Service certificates generated!
) else (
    echo [31mERROR[0m - Failed to generate LLM Service certificates
    pause
    exit /b 1
)

echo.
echo ======================================================================
echo Certificates generated successfully using Docker!
echo.
echo Files created:
echo   - services\vision-service\cert.pem
echo   - services\vision-service\key.pem
echo   - services\llm-service\cert.pem
echo   - services\llm-service\key.pem
echo.
echo Certificates valid for 365 days
echo WARNING: These are self-signed certificates for development only
echo ======================================================================
echo.

pause