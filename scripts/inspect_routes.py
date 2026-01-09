from main import app
for r in app.routes:
    if r.path == '/tables/status':
        print('route:', r.path, r.name, r.methods)
