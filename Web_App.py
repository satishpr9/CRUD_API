from fastapi import FastAPI,HTTPException,Depends
from pydantic import BaseModel,EmailStr
import mysql.connector
from mysql.connector import Error
import hashlib
from contextlib import contextmanager

DB_CONFIG={
    "host":"localhost",
    "user":"root",
    "password":"",
    "database":"mydatabase"

}
class UserCreate(BaseModel):
    username:str
    password:str
    email:EmailStr

class UserResponse(BaseModel):
    id:int
    username:str
    email:str

class UserLogin(BaseModel):
    username:str
    password:str

@contextmanager
def get_db_connection():
    connection=None
    try:
        connection = mysql.connector.connect(**DB_CONFIG)
        yield connection
    except Error as e:
        print(f"Database Error:{e}")
        raise HTTPException(status_code=500, detail="Database connection failed")
    finally:
        if connection and connection.is_connected():
            connection.close()
            
app=FastAPI()

def hash_password(password:str)->str:
    return hashlib.sha256(password.encode()).hexdigest()

@app.on_event("startup")
async def startup_event():
    try:
        with get_db_connection() as mydb:
            cursor=mydb.cursor()
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS users(
                   id INT AUTO_INCREMENT PRIMARY KEY,
                   username VARCHAR(50) UNIQUE NOT NULL,
                   password VARCHAR(255) NOT NULL,
                   email VARCHAR(100) UNIQUE NOT NULL,
                   created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP           
                )    
            """)
            mydb.commit() 

            cursor.close()
            print("✓ Connected to MySQL database and tables initialized.")  
    except Error as e:
        print(f"Error initializing database:{e}")
@app.get("/")
async def root():
    return {"message":"Hi Satish Here", "status":"running"}

@app.post("/users/",response_model=UserResponse,status_code=201)
async def create_user(user:UserCreate):
    try:
        with get_db_connection() as mydb:
            cursor = mydb.cursor()

            # check if user exisrts
            cursor.execute("SELECT id FROM users WHERE username = %s",(user.username,))
            if cursor.fetchone():
                raise HTTPException(status_code=400, detail="Username already exists")
            
            cursor.execute("SELECT id FROM users WHERE email=%s",(user.email,))
            if cursor.fetchone():
                raise HTTPException(status_code=400, detail="Email already exists")
            
            # insert new user
            hashed_password=hash_password(user.password)
            cursor.execute("INSERT INTO users(username, password, email) VALUES (%s,%s,%s)",
            (user.username,hashed_password,user.email))
            mydb.commit()
            cursor.close()
            user_id=cursor.lastrowid
            return UserResponse(id=user_id,username=user.username,email=user.email)
    except HTTPException:
        raise
    except Error as e:
        raise HTTPException(status_code=500, detail=f"Database error:{str(e)}")

@app.post("/users/login")
async def login_user(credentials:UserLogin):
    # Aunthenticate a user
    try:
        with get_db_connection() as mydb:
            cursor=mydb.cursor(dictionary=True)
            hashed_password=hash_password(credentials.password)

            cursor.execute("SELECT id, username,email FROM users WHERE username = %s AND password = %s",
            (credentials.username,hashed_password))
            user=cursor.fetchone()
            if not user:
                raise HTTPException(status_code=401, detail="invalid username or password")
            return {"message":"login successful","user":user}
    except HTTPException:
        raise
    except Error as e:
        raise HTTPException(status_code=500, detail=f"Database error:{str(e)}")

@app.get("/users/{user_id}", response_model=UserResponse )
async def get_user(user_id:int):
    # get user by id 
    try:
        with get_db_connection() as mydb:
            cursor=mydb.cursor(dictionary=True)
            cursor.execute("SELECT id,username,email FROM users WHERE id=%s",(user_id,))
            user=cursor.fetchone()
            if not user:
                raise HTTPException(status_code=404, detail="User not found")
            return UserResponse(**user)
    except HTTPException:
        raise
    except Error as e:
        raise HTTPException(status_code=500,detail=f"Database error: {str(e)}")

@app.get("/users/",response_model=list[UserResponse])
async def get_all_users():
    # get all users
    try:
        with get_db_connection() as mydb:
            cursor=mydb.cursor(dictionary=True)
            cursor.execute("SELECT id, username, email FROM users")
            users=cursor.fetchall()
            return [UserResponse(**user) for user in users]
    except Error as e:
        raise HTTPException(status_code=500,detail=f"Database Error")
    
@app.delete("/users/{user_id}")
async def delete_user(user_id:int):
        # delete a user
    try:
        with get_db_connection() as mydb:
            cursor=mydb.cursor()
            cursor.execute("DELETE FROM users WHERE id = %s",(user_id,))
            mydb.commit()

            if cursor.rowcount==0:
                raise HTTPException(status_code=404, detail="User not found")
            return {"message":"User deleted successfully"}
    except HTTPException:
        raise
    except Error as e:
        raise HTTPException(status_code=500,detail=f"Database error: {str(e)}")
        