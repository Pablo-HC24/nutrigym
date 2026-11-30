@echo off
setlocal
title NutriGym - instalar e iniciar
set "NUTRIGYM_LAUNCHER=%~f0"
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -Command "$s=[IO.File]::ReadAllText($env:NUTRIGYM_LAUNCHER); $p=($s -split '(?m)^#==POWERSHELL==\r?$')[1]; & ([ScriptBlock]::Create($p))"
if errorlevel 1 (
  echo.
  echo No se pudo iniciar NutriGym. Revisa el mensaje anterior y vuelve a ejecutar este archivo.
  pause
  exit /b 1
)
exit /b 0
#==POWERSHELL==
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
try {
    # Fast path: verify the application AND its database before doing any setup.
    try {
        $api = Invoke-RestMethod 'http://127.0.0.1:8077/openapi.json' -TimeoutSec 3
        if ($api.info.title -eq 'NutriGym API') {
            try {
                $null = Invoke-WebRequest 'http://127.0.0.1:8077/api/auth/login' -Method Post -ContentType 'application/json' -Body '{"correo":"launcher-check@invalid.invalid","contrasena":"health-check"}' -UseBasicParsing -TimeoutSec 5
            } catch {
                if ($_.Exception.Response.StatusCode.value__ -eq 401) {
                    Start-Process 'http://127.0.0.1:8077'
                    Write-Host 'NutriGym ya esta funcionando. Abriendo el navegador.'
                    exit 0
                }
            }
        }
    } catch { }

    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = New-Object Security.Principal.WindowsPrincipal($identity)
    if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
        Write-Host 'Solicitando permisos de administrador...'
        # Pass the filename as data, without interpolating it into shell source.
        $encodedPath = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($env:NUTRIGYM_LAUNCHER))
        $code = '$env:NUTRIGYM_LAUNCHER=[Text.Encoding]::Unicode.GetString([Convert]::FromBase64String(''' + $encodedPath + ''')); $s=[IO.File]::ReadAllText($env:NUTRIGYM_LAUNCHER); & ([ScriptBlock]::Create(($s -split ''(?m)^#==POWERSHELL==\r?$'')[1]))'
        $encoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($code))
        $child = Start-Process powershell.exe -Verb RunAs -ArgumentList @('-NoLogo','-NoProfile','-ExecutionPolicy','Bypass','-EncodedCommand',$encoded) -PassThru -Wait
        exit $child.ExitCode
    }
    if (-not [Environment]::Is64BitOperatingSystem) { throw 'Se necesita Windows de 64 bits.' }
    $base = Join-Path $env:LOCALAPPDATA 'NutriGym'
    New-Item -ItemType Directory -Force -Path $base | Out-Null
    $candidates = @((Join-Path $base 'python\python.exe'))
    $candidates += @(Get-Command python.exe -All -ErrorAction SilentlyContinue | Where-Object Source -NotLike '*WindowsApps*' | Select-Object -ExpandProperty Source)
    $candidates += @(Get-ChildItem "$env:LOCALAPPDATA\Programs\Python\Python*\python.exe", "$env:ProgramFiles\Python*\python.exe" -ErrorAction SilentlyContinue | Select-Object -ExpandProperty FullName)
    $pyLauncher = Get-Command py.exe -ErrorAction SilentlyContinue
    if ($pyLauncher) {
        $fromLauncher = & $pyLauncher.Source -3 -c 'import sys; print(sys.executable)' 2>$null
        if ($LASTEXITCODE -eq 0) { $candidates += $fromLauncher }
    }
    $python = $null
    foreach ($candidate in ($candidates | Select-Object -Unique)) {
        if (Test-Path -LiteralPath $candidate) {
            & $candidate -c 'import sys,ssl,venv; sys.exit(0 if sys.version_info >= (3,11) else 1)' 2>$null
            if ($LASTEXITCODE -eq 0) { $python = $candidate; break }
        }
    }
    if (-not $python) {
        Write-Host 'Descargando e instalando Python (solo la primera vez)...'
        $installer = Join-Path $base 'python-3.13.12-amd64.exe'
        $hash = '96159fcb523ae404b707186a75b4104ee23851e476a5e838e14584cf1e03f981'
        if (-not (Test-Path $installer) -or (Get-FileHash $installer -Algorithm SHA256).Hash -ne $hash) {
            Invoke-WebRequest 'https://www.python.org/ftp/python/3.13.12/python-3.13.12-amd64.exe' -OutFile $installer -UseBasicParsing -TimeoutSec 600
        }
        if ((Get-FileHash $installer -Algorithm SHA256).Hash -ne $hash) { throw 'La descarga de Python no coincide con su SHA256.' }
        if ((Get-AuthenticodeSignature $installer).Status -ne 'Valid') { throw 'La firma del instalador de Python no es valida.' }
        $target = Join-Path $base 'python'
        $process = Start-Process $installer -ArgumentList @('/quiet','InstallAllUsers=0','Include_launcher=0','Include_test=0','PrependPath=0',('TargetDir="' + $target + '"')) -PassThru -Wait
        if ($process.ExitCode -notin @(0,3010)) { throw "El instalador de Python devolvio $($process.ExitCode)." }
        $python = Join-Path $target 'python.exe'
    }
    $source = [IO.File]::ReadAllText($env:NUTRIGYM_LAUNCHER)
    $payload = ($source -split '(?m)^#==PYTHON==\r?$', 2)[1]
    $payload | & $python - $env:NUTRIGYM_LAUNCHER
    exit $LASTEXITCODE
} catch {
    Write-Host ('ERROR: ' + $_.Exception.Message) -ForegroundColor Red
    Read-Host 'Presiona Enter para cerrar'
    exit 1
}
#==POWERSHELL==
#==PYTHON==
import ctypes
import getpass
import hashlib
import json
import logging
import msvcrt
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import zipfile

DEBUG = os.environ.get("NUTRIGYM_DEBUG", "1") != "0"
BASE = Path(os.environ["LOCALAPPDATA"]) / "NutriGym"
URL = "http://127.0.0.1:8077"
HIDDEN = subprocess.CREATE_NO_WINDOW
REQUIRED = ("app.py", "basedatos.py", "basedatos.sql", "calculo.py", "instalar.py", "requirements.txt", "web/index.html")


def report(message, debug=True):
    logging.info(message)
    if debug:
        print(message, flush=True)


def run(arguments, cwd=None, debug=True, **kwargs):
    report("Ejecutando: " + str(arguments[0]) + " " + " ".join(str(a) for a in arguments[1:3]), debug)
    subprocess.run([str(a) for a in arguments], cwd=cwd, check=True, **kwargs)


def download(url, destination, expected=None, debug=True):
    destination = Path(destination)
    if destination.exists() and expected and hashlib.sha256(destination.read_bytes()).hexdigest() == expected:
        return
    report("Descargando " + url, debug)
    partial = destination.with_suffix(destination.suffix + ".part")
    for attempt in range(3):
        try:
            with urllib.request.urlopen(url, timeout=60) as response, partial.open("wb") as output:
                while chunk := response.read(1024 * 1024):
                    output.write(chunk)
            if expected and hashlib.sha256(partial.read_bytes()).hexdigest() != expected:
                raise RuntimeError("La descarga no coincide con el SHA256 oficial.")
            partial.replace(destination)
            return
        except (OSError, urllib.error.URLError):
            if attempt == 2:
                raise
            time.sleep(2)


def extract(archive, target, debug=True):
    report("Extrayendo " + str(archive), debug)
    target = Path(target).resolve()
    with zipfile.ZipFile(archive) as package:
        for member in package.infolist():
            if not (target / member.filename).resolve().is_relative_to(target):
                raise RuntimeError("El ZIP contiene una ruta no permitida.")
        package.extractall(target)


def healthy(debug=True):
    try:
        with urllib.request.urlopen(URL + "/openapi.json", timeout=2) as response:
            if json.load(response).get("info", {}).get("title") != "NutriGym API":
                return False
        request = urllib.request.Request(URL + "/api/auth/login", data=b'{"correo":"launcher-check@invalid.invalid","contrasena":"health-check"}', headers={"Content-Type": "application/json"})
        try:
            urllib.request.urlopen(request, timeout=3).close()
        except urllib.error.HTTPError as error:
            return error.code == 401
    except (OSError, ValueError):
        pass
    return False


def listening(port, debug=True):
    with socket.socket() as connection:
        connection.settimeout(0.5)
        return connection.connect_ex(("127.0.0.1", int(port))) == 0


def project_folder(launcher, debug=True):
    parent = Path(launcher).resolve().parent
    if all((parent / name).is_file() for name in REQUIRED):
        return parent
    target = BASE / "proyecto"
    if all((target / name).is_file() for name in REQUIRED):
        return target
    archive = BASE / "nutrigym-main.zip"
    download("https://codeload.github.com/Pablo-HC24/nutrigym/zip/refs/heads/main", archive, debug=debug)
    stage = BASE / ("descarga-" + secrets.token_hex(4))
    extract(archive, stage, debug)
    source = stage / "nutrigym-main"
    if not all((source / name).is_file() for name in REQUIRED):
        raise RuntimeError("El proyecto descargado esta incompleto.")
    target.mkdir(exist_ok=True)
    # Recover an interrupted first download without overwriting user data.
    for item in source.rglob("*"):
        relative = item.relative_to(source)
        dest = target / relative
        if item.is_dir():
            dest.mkdir(exist_ok=True)
        elif not dest.exists():
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(item.read_bytes())
    return target


def dependencies(project, debug=True):
    python = project / ".venv/Scripts/python.exe"
    probe = subprocess.run([str(python), "-c", "import sys; assert sys.version_info >= (3,11)"], capture_output=True) if python.exists() else None
    if not probe or probe.returncode:
        run([sys.executable, "-m", "venv", project / ".venv"], debug=debug)
    check = """import importlib.metadata as m, pathlib, re, sys
for line in pathlib.Path('requirements.txt').read_text().splitlines():
    line = line.strip()
    if not line or line.startswith('#'): continue
    name, version = line.split('==')
    name = re.sub(r'\\[.*?\\]', '', name)
    if m.version(name) != version: sys.exit(1)
import fastapi, uvicorn, pymysql, pydantic, pytest, httpx
"""
    result = subprocess.run([str(python), "-c", check], cwd=project, capture_output=True)
    if result.returncode:
        run([python, "-m", "pip", "install", "-r", "requirements.txt"], cwd=project, debug=debug)
        run([python, "-m", "pip", "check"], cwd=project, debug=debug)
    else:
        report("Dependencias listas; se omite su instalacion.", debug)
    return python


def read_env(project, debug=True):
    path = project / ".env"
    values = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.strip().startswith("#"):
                key, value = line.split("=", 1)
                values[key.strip()] = value.strip()
    return values


def private_database(runtime, debug=True):
    # A clean Windows installation may not have MariaDB's C++ runtime yet.
    try:
        ctypes.WinDLL("vcruntime140.dll")
        ctypes.WinDLL("vcruntime140_1.dll")
        ctypes.WinDLL("msvcp140.dll")
    except OSError:
        redistributable = runtime / "vc_redist.x64.exe"
        download("https://aka.ms/vs/17/release/vc_redist.x64.exe", redistributable, debug=debug)
        signature = subprocess.run(["powershell.exe", "-NoProfile", "-Command", "if ((Get-AuthenticodeSignature -LiteralPath $env:NUTRIGYM_VC_INSTALLER).Status -ne 'Valid') { exit 1 }"], env={**os.environ, "NUTRIGYM_VC_INSTALLER": str(redistributable)})
        if signature.returncode:
            raise RuntimeError("La firma del instalador de Visual C++ no es valida.")
        report("Instalando el componente Visual C++ de MariaDB...", debug)
        installed = subprocess.run([str(redistributable), "/install", "/quiet", "/norestart"])
        if installed.returncode not in (0, 1638, 3010):
            raise RuntimeError("No se pudo instalar Visual C++: " + str(installed.returncode))
    state_path = runtime / "database.json"
    version = "11.4.9"
    home = runtime / ("mariadb-" + version + "-winx64")
    server = home / "bin/mariadbd.exe"
    if not server.exists():
        archive = runtime / "mariadb.zip"
        download(f"https://archive.mariadb.org/mariadb-{version}/winx64-packages/mariadb-{version}-winx64.zip", archive, "802f9f40a9dca774a3ba62f39c21093942954f178d6d7d458dc51453929bcdda", debug)
        extract(archive, runtime, debug)
    if not state_path.exists():
        port = next((p for p in range(3307, 3400) if not listening(p, debug)), None)
        if port is None:
            raise RuntimeError("No hay puertos disponibles para la base de datos.")
        state = {"port": port, "password": secrets.token_urlsafe(24)}
        state_path.write_text(json.dumps(state), encoding="utf-8")
    state = json.loads(state_path.read_text(encoding="utf-8"))
    data = runtime / "datos"
    if not (data / "mysql").is_dir():
        installer = home / "bin/mariadb-install-db.exe"
        if not installer.exists():
            installer = home / "bin/mysql_install_db.exe"
        run([installer, "--datadir=" + str(data), "--password=" + state["password"], "--port=" + str(state["port"])], debug=False, stdout=subprocess.DEVNULL)
    if not listening(state["port"], debug):
        report("Iniciando la base de datos local de NutriGym...", debug)
        with (runtime / "database-console.log").open("ab") as output:
            process = subprocess.Popen([str(server), "--no-defaults", "--basedir=" + str(home), "--datadir=" + str(data), "--port=" + str(state["port"]), "--bind-address=127.0.0.1", "--console"], stdout=output, stderr=subprocess.STDOUT, creationflags=HIDDEN)
        for _ in range(120):
            if listening(state["port"], debug):
                break
            if process.poll() is not None:
                raise RuntimeError("MariaDB no inicio. Revisa " + str(runtime / "database-console.log"))
            time.sleep(0.5)
        else:
            raise RuntimeError("MariaDB no respondio en 60 segundos.")
    return state


def prepare_database(project, runtime, debug=True):
    # This function runs using the venv, where PyMySQL is already installed.
    import pymysql  # pip install -r requirements.txt

    values = read_env(project, debug)
    managed = runtime / "database.json"
    if managed.exists():
        state = private_database(runtime, debug)
        if values and int(values.get("DB_PORT", "3306")) != state["port"]:
            raise RuntimeError("El .env apunta a otra base. No se modifico su configuracion.")
    elif not values:
        # Reuse an already running local MySQL when it accepts the XAMPP defaults.
        try:
            with pymysql.connect(host="127.0.0.1", port=3306, user="root", password="", connect_timeout=2):
                pass
            state = {"port": 3306, "password": ""}
        except pymysql.MySQLError:
            state = private_database(runtime, debug)
    else:
        state = None
        port = int(values.get("DB_PORT", "3306"))
        host = values.get("DB_HOST", "127.0.0.1")
        if host in ("127.0.0.1", "localhost") and not listening(port, debug):
            service = subprocess.run(["powershell.exe", "-NoProfile", "-Command", "$s=Get-Service | Where-Object { $_.Name -match '^(mysql|mariadb)' }; $s | Where-Object Status -ne Running | Start-Service"], capture_output=True)
            xampp = Path(os.environ.get("SystemDrive", "C:")) / "xampp/mysql"
            if not listening(port, debug) and (xampp / "bin/mysqld.exe").exists():
                subprocess.Popen([str(xampp / "bin/mysqld.exe"), "--defaults-file=" + str(xampp / "bin/my.ini"), "--standalone"], cwd=xampp / "bin", stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=HIDDEN)
            for _ in range(40):
                if listening(port, debug):
                    break
                time.sleep(0.5)
    if not values:
        values = {"DB_HOST": "127.0.0.1", "DB_PORT": str(state["port"]), "DB_NAME": "nutrigym", "DB_USER": "nutrigym", "DB_PASSWORD": secrets.token_urlsafe(24), "DOMINIO_INSTITUCIONAL": "aloe.ulima.edu.pe"}
        (project / ".env").write_text("\n".join(k + "=" + v for k, v in values.items()) + "\n", encoding="utf-8")
    ready = False
    demo = False
    try:
        with pymysql.connect(host=values.get("DB_HOST", "127.0.0.1"), port=int(values.get("DB_PORT", "3306")), user=values.get("DB_USER", "nutrigym"), password=values.get("DB_PASSWORD", ""), database=values.get("DB_NAME", "nutrigym"), connect_timeout=4) as connection:
            with connection.cursor() as cursor:
                ready = True
                for database in (values.get("DB_NAME", "nutrigym"), values.get("DB_NAME", "nutrigym") + "_test"):
                    cursor.execute("SELECT TABLE_NAME FROM information_schema.TABLES WHERE TABLE_SCHEMA=%s", (database,))
                    ready = ready and {"usuario", "sesion", "perfil", "meta_nutricional"}.issubset({row[0] for row in cursor.fetchall()})
                if ready:
                    cursor.execute("SELECT id FROM usuario WHERE correo=%s", ("20240001@aloe.ulima.edu.pe",))
                    demo = cursor.fetchone() is not None
    except pymysql.MySQLError:
        pass
    clean = os.environ.copy()
    for key in tuple(clean):
        if key.startswith("DB_") or key in ("DOMINIO_INSTITUCIONAL", "HORAS_SESION"):
            clean.pop(key)
    if not ready:
        report("Preparando las bases y sus tablas...", debug)
        if state:
            clean["ROOT_PASSWORD"] = state["password"]
        elif "ROOT_PASSWORD" not in clean:
            report("La base configurada necesita reparacion o permisos de administrador MySQL.", debug)
            clean["ROOT_PASSWORD"] = getpass.getpass("Contrasena root de MySQL (Enter si esta vacia): ")
        run([sys.executable, "instalar.py"] + ([] if demo else ["--datos-prueba"]), cwd=project, env=clean, debug=debug)
    elif not demo:
        report("Creando unicamente la cuenta de demostracion faltante...", debug)
        run([sys.executable, "-c", "from instalar import cargar_datos_prueba; cargar_datos_prueba()"], cwd=project, env=clean, debug=debug)
    else:
        report("Base, tablas y cuenta de demostracion listas; se conservan los datos.", debug)


def main(debug=True):
    BASE.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(filename=BASE / "instalacion.log", level=logging.INFO, format="%(asctime)s %(message)s")
    launcher = Path(sys.argv[1]).resolve()
    if len(sys.argv) > 2 and sys.argv[2] == "--database":
        prepare_database(Path(sys.argv[3]), Path(sys.argv[4]), debug)
        return
    if healthy(debug):
        os.startfile(URL)
        return
    # Serialize setup even if the user double-clicks several times.
    with (BASE / "instalacion.lock").open("a+b") as lock:
        lock.seek(0)
        lock.write(b"0")
        lock.flush()
        for attempt in range(1200):
            try:
                lock.seek(0)
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
                break
            except OSError:
                if healthy(debug):
                    os.startfile(URL)
                    return
                if attempt % 20 == 0:
                    report("Esperando a la otra instalacion de NutriGym...", debug)
                time.sleep(1)
        else:
            raise RuntimeError("Otra instalacion no termino en 20 minutos.")
        if healthy(debug):
            os.startfile(URL)
            return
        project = project_folder(launcher, debug)
        runtime = BASE / ("runtime-" + hashlib.sha256(str(project).lower().encode()).hexdigest()[:12])
        runtime.mkdir(exist_ok=True)
        report("Proyecto: " + str(project), debug)
        python = dependencies(project, debug)
        payload = launcher.read_text(encoding="utf-8").partition("\n#==PYTHON==\n")[2]
        run([python, "-", launcher, "--database", project, runtime], input=payload, text=True, cwd=project, debug=debug)
        if not healthy(debug):
            if listening(8077, debug):
                # An existing NutriGym process may need a moment after DB recovery.
                for _ in range(10):
                    if healthy(debug):
                        break
                    time.sleep(1)
                else:
                    raise RuntimeError("El puerto 8077 esta ocupado y no responde como NutriGym con base de datos. No se detuvo ningun proceso.")
            else:
                report("Iniciando NutriGym...", debug)
                clean = os.environ.copy()
                for key in tuple(clean):
                    if key.startswith("DB_") or key in ("DOMINIO_INSTITUCIONAL", "HORAS_SESION"):
                        clean.pop(key)
                with (runtime / "servidor.log").open("ab") as output:
                    process = subprocess.Popen([str(python), "-m", "uvicorn", "app:app", "--host", "127.0.0.1", "--port", "8077"], cwd=project, env=clean, stdout=output, stderr=subprocess.STDOUT, creationflags=HIDDEN)
                for _ in range(90):
                    if healthy(debug):
                        break
                    if process.poll() is not None:
                        raise RuntimeError("El servidor se cerro. Revisa " + str(runtime / "servidor.log"))
                    time.sleep(1)
                else:
                    raise RuntimeError("El servidor no estuvo listo en 90 segundos. Revisa " + str(runtime / "servidor.log"))
        report("NutriGym listo: " + URL, debug)
        report("Demo: 20240001@aloe.ulima.edu.pe / NutriGym2026", debug)
        os.startfile(URL)


if __name__ == "__main__":
    try:
        main(DEBUG)
    except Exception as error:
        logging.exception("No se pudo iniciar NutriGym")
        print("\nERROR: " + str(error), flush=True)
        print("Registro: " + str(BASE / "instalacion.log"), flush=True)
        sys.exit(1)
