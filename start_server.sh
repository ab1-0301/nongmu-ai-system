#!/bin/bash
cd "/Users/sudai/Projects/农牧AI系统/backend"
export MYSQL_HOST=""
exec python3 -c "
import sys, os
sys.path.insert(0, '.')
import app.core.database as db
db._engine = 'sqlite'
db.init_db()
from app.main import app
import uvicorn
uvicorn.run(app, host='127.0.0.1', port=8080, log_level='info')
"
