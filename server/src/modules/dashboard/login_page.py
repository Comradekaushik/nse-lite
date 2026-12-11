import string
from pymongo import ReturnDocument
# from db import db
from dashboard import dashboard
from db_config import Users, Wallet, Counters



def valid_password(pw):
    if not (8 <= len(pw) <= 12):
        return False
    has_upper = any(c.isupper() for c in pw)
    has_digit = any(c.isdigit() for c in pw)
    has_special = any(c in string.punctuation for c in pw)
    return has_upper and has_digit and has_special


def valid_pan(pan):
    # PAN numbers are 10 characters, letters and digits only
    return len(pan) == 10 and pan.isalnum()


def next_user_id():
    while True:
        counter = Counters.find_one_and_update(
            {"_id": "user_id"},
            {"$inc": {"seq": 1}},
            upsert=True,
            return_document=ReturnDocument.AFTER,
        )
        user_id = counter["seq"]
        if Users.find_one({"user_id": user_id}) is None:
            return user_id


def signup():
    # Username (must be new)
    while True:
        username = input("Enter your Username: ").strip()
        if username == "":
            print("Username cannot be empty.")
            continue
        if Users.find_one({"user_name": username}):
            print("Username already exists. Try another.")
        else:
            break

    # Password
    while True:
        password = input("Enter your Password: ")
        if valid_password(password):
            break
        print("Password must be 8-12 characters with at least 1 uppercase, 1 number and 1 special character.")

    # PAN number
    while True:
        pan = input("Enter your PAN number: ").strip().upper()
        if valid_pan(pan):
            break
        print("PAN must be 10 characters, letters and numbers only.")

    # Save the user and create the wallet with balance 0
    user_id = next_user_id()
    Users.insert_one({
        "user_id": user_id,
        "user_name": username,
        "password": password,
        "pan_no": pan,
    })
    Wallet.insert_one({"user_id": user_id, "balance": 0})

    print(f"Signup successful! Your User ID is {user_id}")


def login():
    username = input("Username: ").strip()
    password = input("Password: ")

    user = Users.find_one({"user_name": username, "password": password})
    if user:
        print("Login successful.")
        return user["user_id"]
    print("Incorrect credentials.")
    return None


def main():
    while True:
        print("\n1. Sign up\n2. Sign in\n3. Exit")
        choice = input("Choose: ").strip()

        if choice == "1":
            signup()
        elif choice == "2":
            user_id = login()
            if user_id:
                dashboard(user_id)
        elif choice == "3":
            break
        else:
            print("Invalid choice.")


if __name__ == "__main__":
    main()