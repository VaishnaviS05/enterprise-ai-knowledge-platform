from app.schemas.user import UserCreate

user = UserCreate(
    full_name="Vaishnavi Sabale",
    email="vaishnavi@gmail.com",
    password="vaish1234"
)

print(user)