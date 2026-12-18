from app.auth.password import (
    hash_password,
    verify_password
)

password = "vaish123"

hashed = hash_password(password)

print("Original Password:")
print(password)

print("\nHashed Password:")
print(hashed)

print("\nVerify Correct Password:")
print(
    verify_password(
        "vaish123",
        hashed
    )
)

print("\nVerify Wrong Password:")
print(
    verify_password(
        "wrongpassword",
        hashed
    )
)