import sys
sys.path.insert(0, '.')
from storage.db import init_db, get_db, release_db
init_db()
conn = get_db()
cur = conn.cursor()
cur.execute('SELECT COUNT(*) FROM intelligence_documents')
docs = cur.fetchone()[0]
cur.execute('SELECT COUNT(*) FROM claims')
claims = cur.fetchone()[0]
print(f'intelligence_documents: {docs} rows')
print(f'claims: {claims} rows')
# Check what columns claims has
cur.execute("SELECT column_name FROM information_schema.columns WHERE table_name = 'claims'")
cols = [r[0] for r in cur.fetchall()]
print(f'claims columns: {cols}')
release_db(conn)