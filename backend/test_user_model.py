from app.models.user import User

print("Model Name:", User.__tablename__)

print("Columns:")

for column in User.__table__.columns:
    print(column.name, "-", column.type)