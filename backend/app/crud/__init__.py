# Import user-related CRUD (Create, Read, Update, Delete) functions
# from the user module inside the app.crud package.
from app.crud.user import (
    create_user,        # Create a new user in the database
    get_all_users,      # Retrieve all users from the database
    get_user_by_email,  # Find a user using their email address
    get_user_by_id,     # Find a user using their unique ID
)

# Define the public interface of this package.
# Only the functions listed in __all__ will be imported
# when using: from app.crud import *
__all__ = [
    "create_user",
    "get_all_users",
    "get_user_by_email",
    "get_user_by_id",
]