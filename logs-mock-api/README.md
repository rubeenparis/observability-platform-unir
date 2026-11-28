# observability-platform-unir

## Logs Mock Api

### Entorno
```bash
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install fastapi uvicorn[standard]
deactivate
```

#### Recoger las dependencias en un fichero
```bash
pip freeze > requirements.txt
```

#### Instalar las dependencias
```bash
pip install -r requirements.txt
```

### Ejecutar aplicación
```bash
uvicorn app.main:app
```