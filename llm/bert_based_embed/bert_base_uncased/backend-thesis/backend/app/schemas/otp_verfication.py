from pydantic import BaseModel, EmailStr

class OTPRequest(BaseModel):
    """Schema for OTP request."""
    email: EmailStr
class OTPVerificationRequest(BaseModel):
    """Schema for OTP verification request."""
    email: EmailStr
    otp_code: str
    
class ForgotPasswordOTPRequest(BaseModel):
    """Schema for forgot password OTP request."""
    email: EmailStr

class ResetPasswordOTPRequest(BaseModel):
    """Schema for reset password with OTP."""
    email: EmailStr
    new_password: str