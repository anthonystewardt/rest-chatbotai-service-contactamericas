
# Conexion via terminal al websocket

```bash
  websocat ws://localhost:8000/ws/chat
```

```bash
  {"type":"join","conversation_id":"385c2b46-c956-4188-919a-866f146e91b4","history_window":12}

  {"type":"join","conversation_id":"7ce0ec76-30dd-48c1-b674-7a24342f6815","org_id":"acme","history_window":12}
```

```bash
{"type":"user_message","text":"de que tienes conocimiento?"}
```

## Migraciones

```bash
   # 1. crear una nueva migracion
   docker compose exec api alembic -c app/alembic.ini revision -m "descripcion de la migracion"
```

```bash
  # Editar el archivo generado(agregar columnas, índices, constraints, etc.)
```

```bash
  # 3. aplicar la migracion
  docker compose exec api alembic -c app/alembic.ini revision -m "descripcion de la migracion"

  docker compose exec api alembic -c app/alembic.ini upgrade head

```

revisar el estado

```bash
 # 4. revisar el estado
docker compose exec api alembic -c app/alembic.ini current
```

{"type":"join","conversation_id":"8e4c5357-3896-4311-b67b-8382326592a0","org_id":"invest9","history_window":12}

{"type":"user_message","text":"de que trata?"}
{"type":"user_message","text":"quisiera saber mi saldo"}
{"type":"user_message","text":"cuales son los correos de los investigadores?"}
{"type":"user_message","text":"73451209"}
{"type":"user_message","text":"¿Qué relación existe entre la frecuencia del servicio de recolección y la conciencia ambiental en los adultos visitantes?"}
