from app.auth.jwt_handler import (
    create_access_token,
    verify_access_token
)

# Data to include inside JWT
data = {
    "sub": "vaishnavi@gmail.com"
}

token = create_access_token(data)

print("Generated JWT Token:\n")
print(token)

print("\nDecoded Payload:\n")
print(
    verify_access_token(token)
)