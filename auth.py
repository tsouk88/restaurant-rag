import os
from dotenv import load_dotenv
from datetime import datetime, timedelta , timezone
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi import HTTPException
from fastapi import Depends
import jwt


load_dotenv()
security = HTTPBearer()
secretkey=os.getenv("SECRET_KEY")

def create_token(username:str) :
    payload = {
    "sub": username,
    "exp": datetime.now(timezone.utc) + timedelta(minutes=60)
    }
    token=jwt.encode(payload, secretkey, algorithm="HS256")
    return token

async def verify_token(credentials: HTTPAuthorizationCredentials = Depends(security)):
    try:
        token = credentials.credentials
        verification=jwt.decode(token, secretkey, algorithms=["HS256"])
        return verification
    except Exception as e:
        print(f"Error while Verifying")
        raise HTTPException(status_code=401, detail="Invalid token")

   

    

