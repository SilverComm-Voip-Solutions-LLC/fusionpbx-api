from fastapi import HTTPException


class ApiError(HTTPException):
    def __init__(self, status_code: int, message: str) -> None:
        super().__init__(status_code=status_code, detail={"code": str(status_code), "message": message})
