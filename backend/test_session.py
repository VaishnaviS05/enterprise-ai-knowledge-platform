from sqlalchemy import text
from app.database.session import SessionLocal

db = SessionLocal()

try:
    result = db.execute(text("SELECT current_database();"))
    print("✅ Session Created Successfully")
    print("Current Database:", result.scalar())

finally:
    db.close()
    print("✅ Session Closed")