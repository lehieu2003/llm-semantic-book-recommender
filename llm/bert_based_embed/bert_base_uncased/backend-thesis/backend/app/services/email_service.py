"""
Email service for sending verification emails and other notifications
"""
import os
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Dict, Optional
import logging

logger = logging.getLogger(__name__)

class EmailService:
    """Service for sending emails"""
    
    def __init__(self):
        self.smtp_server = os.getenv("SMTP_SERVER", "smtp.gmail.com")
        self.smtp_port = int(os.getenv("SMTP_PORT", "587"))
        self.smtp_username = os.getenv("SMTP_USERNAME")
        self.smtp_password = os.getenv("SMTP_PASSWORD")
        self.from_email = os.getenv("FROM_EMAIL", self.smtp_username)
        self.base_url = os.getenv("BASE_URL", "http://localhost:8000")
    
    async def send_otp_email(self, to_email: str, otp_code: str, username: str) -> Dict:
        """
        Send OTP verification email to user (for mobile)
        
        Args:
            to_email: Recipient email address
            otp_code: 6-digit OTP code
            username: User's username
            
        Returns:
            Dict with success status and message
        """
        try:
            subject = "Mã xác minh OTP - Book Recommender"
            
            # HTML email content
            html_content = f"""
            <!DOCTYPE html>
            <html>
            <head>
                <meta charset="UTF-8">
                <title>Mã xác minh OTP</title>
            </head>
            <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
                <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                    <div style="background: linear-gradient(135deg, #4CAF50 0%, #45a049 100%); color: white; padding: 30px; border-radius: 10px 10px 0 0; text-align: center;">
                        <h1 style="margin: 0; font-size: 28px;">📚 Book Recommender</h1>
                        <p style="margin: 10px 0 0 0; font-size: 16px;">Mã xác minh OTP</p>
                    </div>
                    
                    <div style="background: #f9f9f9; padding: 30px; border-radius: 0 0 10px 10px;">
                        <h2 style="color: #333; margin-top: 0;">Chào {username}! 👋</h2>
                        
                        <p style="font-size: 16px; margin-bottom: 20px;">
                            Đây là mã OTP để xác minh tài khoản của bạn:
                        </p>
                        
                        <div style="text-align: center; margin: 30px 0;">
                            <div style="background: linear-gradient(135deg, #4CAF50 0%, #45a049 100%); 
                                        color: white; 
                                        padding: 20px; 
                                        border-radius: 10px; 
                                        font-size: 32px; 
                                        font-weight: bold;
                                        font-family: 'Courier New', monospace;
                                        letter-spacing: 8px;
                                        display: inline-block;
                                        box-shadow: 0 4px 8px rgba(0,0,0,0.1);">
                                {otp_code}
                            </div>
                        </div>
                        
                        <p style="font-size: 16px; text-align: center; color: #666;">
                            Nhập mã này vào ứng dụng để hoàn tất xác minh tài khoản
                        </p>
                        
                        <div style="border-top: 1px solid #ddd; padding-top: 20px; margin-top: 30px;">
                            <p style="font-size: 12px; color: #999; margin: 0;">
                                ⏰ Mã OTP này sẽ hết hạn sau 15 phút.<br>
                                🔒 Không chia sẻ mã này với bất kỳ ai.<br>
                                📱 Nếu bạn không yêu cầu mã này, vui lòng bỏ qua email.
                            </p>
                        </div>
                    </div>
                </div>
            </body>
            </html>
            """
            
            # Plain text version
            text_content = f"""
            Chào {username}!
            
            Mã OTP để xác minh tài khoản của bạn là: {otp_code}
            
            Nhập mã này vào ứng dụng để hoàn tất xác minh tài khoản.
            
            Mã này sẽ hết hạn sau 15 phút.
            Không chia sẻ mã này với bất kỳ ai.
            
            Nếu bạn không yêu cầu mã này, vui lòng bỏ qua email.
            
            Trân trọng,
            Book Recommender Team
            """
            
            return await self._send_email(
                to_email=to_email,
                subject=subject,
                html_content=html_content,
                text_content=text_content
            )
            
        except Exception as e:
            logger.error(f"Error sending OTP email: {str(e)}")
            return {
                "success": False,
                "error": f"Failed to send OTP email: {str(e)}"
            }

    async def send_forgot_password_otp_email(self, to_email: str, otp_code: str, username: str) -> Dict:
        """
        Send forgot password OTP verification email to user (for mobile)
        
        Args:
            to_email: Recipient email address
            otp_code: 6-digit OTP code
            username: User's username
            
        Returns:
            Dict with success status and message
        """
        try:
            subject = "Mã OTP đặt lại mật khẩu - Book Recommender"
            
            # HTML email content
            html_content = f"""
            <!DOCTYPE html>
            <html>
            <head>
                <meta charset="UTF-8">
                <title>Mã OTP đặt lại mật khẩu</title>
            </head>
            <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
                <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                    <div style="background: linear-gradient(135deg, #ff6b6b 0%, #ffa500 100%); color: white; padding: 30px; border-radius: 10px 10px 0 0; text-align: center;">
                        <h1 style="margin: 0; font-size: 28px;">📚 Book Recommender</h1>
                        <p style="margin: 10px 0 0 0; font-size: 16px;">Mã OTP đặt lại mật khẩu</p>
                    </div>
                    
                    <div style="background: #f9f9f9; padding: 30px; border-radius: 0 0 10px 10px;">
                        <h2 style="color: #333; margin-top: 0;">Chào {username}! 👋</h2>
                        
                        <p style="font-size: 16px; margin-bottom: 20px;">
                            Bạn đã yêu cầu đặt lại mật khẩu. Đây là mã OTP để xác minh:
                        </p>
                        
                        <div style="text-align: center; margin: 30px 0;">
                            <div style="background: linear-gradient(135deg, #ff6b6b 0%, #ffa500 100%); 
                                        color: white; 
                                        padding: 20px; 
                                        border-radius: 10px; 
                                        font-size: 32px; 
                                        font-weight: bold;
                                        font-family: 'Courier New', monospace;
                                        letter-spacing: 8px;
                                        display: inline-block;
                                        box-shadow: 0 4px 8px rgba(0,0,0,0.1);">
                                {otp_code}
                            </div>
                        </div>
                        
                        <p style="font-size: 16px; text-align: center; color: #666;">
                            Nhập mã này vào ứng dụng để đặt lại mật khẩu
                        </p>
                        
                        <div style="border-top: 1px solid #ddd; padding-top: 20px; margin-top: 30px;">
                            <p style="font-size: 12px; color: #999; margin: 0;">
                                ⏰ Mã OTP này sẽ hết hạn sau 15 phút.<br>
                                🔒 Không chia sẻ mã này với bất kỳ ai.<br>
                                📱 Nếu bạn không yêu cầu đặt lại mật khẩu, vui lòng bỏ qua email này.
                            </p>
                        </div>
                    </div>
                </div>
            </body>
            </html>
            """
            
            # Plain text version
            text_content = f"""
            Chào {username}!
            
            Bạn đã yêu cầu đặt lại mật khẩu.
            
            Mã OTP để đặt lại mật khẩu: {otp_code}
            
            Nhập mã này vào ứng dụng để đặt lại mật khẩu.
            
            Mã này sẽ hết hạn sau 15 phút.
            Không chia sẻ mã này với bất kỳ ai.
            
            Nếu bạn không yêu cầu đặt lại mật khẩu, vui lòng bỏ qua email này.
            
            Trân trọng,
            Book Recommender Team
            """
            
            return await self._send_email(
                to_email=to_email,
                subject=subject,
                html_content=html_content,
                text_content=text_content
            )
            
        except Exception as e:
            logger.error(f"Error sending forgot password OTP email: {str(e)}")
            return {
                "success": False,
                "error": f"Failed to send forgot password OTP email: {str(e)}"
            }

    async def send_password_reset_email(self, to_email: str, reset_token: str, username: str) -> Dict:
        """
        Send password reset email to user
        
        Args:
            to_email: Recipient email address
            reset_token: Password reset token
            username: User's username
            
        Returns:
            Dict with success status and message
        """
        try:
            reset_url = f"{self.base_url}/reset-password?token={reset_token}"
            
            subject = "Đặt lại mật khẩu - Book Recommender"
            
            # HTML email content
            html_content = f"""
            <!DOCTYPE html>
            <html>
            <head>
                <meta charset="UTF-8">
                <title>Đặt lại mật khẩu</title>
            </head>
            <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
                <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                    <div style="background: linear-gradient(135deg, #ff6b6b 0%, #ffa500 100%); color: white; padding: 30px; border-radius: 10px 10px 0 0; text-align: center;">
                        <h1 style="margin: 0; font-size: 28px;">📚 Book Recommender</h1>
                        <p style="margin: 10px 0 0 0; font-size: 16px;">Đặt lại mật khẩu</p>
                    </div>
                    
                    <div style="background: #f9f9f9; padding: 30px; border-radius: 0 0 10px 10px;">
                        <h2 style="color: #333; margin-top: 0;">Chào {username}! 👋</h2>
                        
                        <p style="font-size: 16px; margin-bottom: 20px;">
                            Chúng tôi đã nhận được yêu cầu đặt lại mật khẩu cho tài khoản của bạn. 
                            Nhấn vào nút bên dưới để đặt lại mật khẩu:
                        </p>
                        
                        <div style="text-align: center; margin: 30px 0;">
                            <a href="{reset_url}" 
                               style="background: linear-gradient(135deg, #ff6b6b 0%, #ffa500 100%); 
                                      color: white; 
                                      padding: 15px 30px; 
                                      text-decoration: none; 
                                      border-radius: 5px; 
                                      font-size: 16px; 
                                      font-weight: bold;
                                      display: inline-block;">
                                🔑 Đặt lại mật khẩu
                            </a>
                        </div>
                        
                        <p style="font-size: 14px; color: #666; margin-top: 30px;">
                            Nếu nút không hoạt động, bạn có thể copy và paste link sau vào trình duyệt:
                        </p>
                        <p style="font-size: 12px; color: #999; word-break: break-all; background: #eee; padding: 10px; border-radius: 5px;">
                            {reset_url}
                        </p>
                        
                        <div style="border-top: 1px solid #ddd; padding-top: 20px; margin-top: 30px;">
                            <p style="font-size: 12px; color: #999; margin: 0;">
                                ⏰ Link đặt lại mật khẩu này sẽ hết hạn sau 1 giờ.<br>
                                🔒 Nếu bạn không yêu cầu đặt lại mật khẩu, vui lòng bỏ qua email này.
                            </p>
                        </div>
                    </div>
                </div>
            </body>
            </html>
            """
            
            # Plain text version
            text_content = f"""
            Chào {username}!
            
            Chúng tôi đã nhận được yêu cầu đặt lại mật khẩu cho tài khoản của bạn.
            
            Để đặt lại mật khẩu, vui lòng truy cập link sau:
            
            {reset_url}
            
            Link này sẽ hết hạn sau 1 giờ.
            
            Nếu bạn không yêu cầu đặt lại mật khẩu, vui lòng bỏ qua email này.
            
            Trân trọng,
            Book Recommender Team
            """
            
            return await self._send_email(
                to_email=to_email,
                subject=subject,
                html_content=html_content,
                text_content=text_content
            )
            
        except Exception as e:
            logger.error(f"Error sending password reset email: {str(e)}")
            return {
                "success": False,
                "error": f"Failed to send password reset email: {str(e)}"
            }
    
    async def _send_email(self, to_email: str, subject: str, html_content: str, text_content: str) -> Dict:
        """
        Internal method to send email using SMTP
        
        Args:
            to_email: Recipient email address
            subject: Email subject
            html_content: HTML version of email content
            text_content: Plain text version of email content
            
        Returns:
            Dict with success status and message
        """
        try:
            # Check if SMTP credentials are configured
            if not self.smtp_username or not self.smtp_password:
                logger.warning("SMTP credentials not configured. Email sending disabled.")
                return {
                    "success": True,
                    "message": "Email sending is disabled in development mode",
                    "note": "In production, configure SMTP settings to send actual emails"
                }
            
            # Create message
            msg = MIMEMultipart("alternative")
            msg["Subject"] = subject
            msg["From"] = self.from_email
            msg["To"] = to_email
            
            # Add text and HTML versions
            text_part = MIMEText(text_content, "plain", "utf-8")
            html_part = MIMEText(html_content, "html", "utf-8")
            
            msg.attach(text_part)
            msg.attach(html_part)
            
            # Send email
            with smtplib.SMTP(self.smtp_server, self.smtp_port) as server:
                server.starttls()
                server.login(self.smtp_username, self.smtp_password)
                server.send_message(msg)
            
            logger.info(f"Email sent successfully to {to_email}")
            return {
                "success": True,
                "message": f"Email sent successfully to {to_email}"
            }
            
        except Exception as e:
            logger.error(f"Error sending email to {to_email}: {str(e)}")
            return {
                "success": False,
                "error": f"Failed to send email: {str(e)}"
            }

# Singleton instance
email_service = EmailService()

def get_email_service() -> EmailService:
    """Dependency to get email service instance"""
    return email_service