"""
用户认证模块
提供：密码加密、JWT token 生成与验证、登录装饰器
"""
import os
import time
import hashlib
import hmac
import json
from functools import wraps
from flask import request, jsonify

# JWT 密钥（生产环境应使用环境变量）
JWT_SECRET = os.environ.get('JWT_SECRET', 'law-ai-assistant-secret-key-2026')
JWT_EXPIRY = 7 * 24 * 3600  # token 有效期 7 天


def hash_password(password, salt=None):
    """使用 HMAC-SHA256 对密码进行加密"""
    if salt is None:
        salt = os.urandom(16).hex()
    password_hash = hmac.new(
        salt.encode('utf-8'),
        password.encode('utf-8'),
        hashlib.sha256
    ).hexdigest()
    return f"{salt}${password_hash}"


def verify_password(password, stored_hash):
    """验证密码是否正确"""
    if '$' not in stored_hash:
        return False
    salt, original_hash = stored_hash.split('$', 1)
    new_hash = hmac.new(
        salt.encode('utf-8'),
        password.encode('utf-8'),
        hashlib.sha256
    ).hexdigest()
    return new_hash == original_hash


def generate_token(user_id, username):
    """生成 JWT token（简化版：header.payload.signature）"""
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "user_id": user_id,
        "username": username,
        "iat": int(time.time()),
        "exp": int(time.time()) + JWT_EXPIRY
    }
    
    header_b64 = _base64url_encode(json.dumps(header))
    payload_b64 = _base64url_encode(json.dumps(payload))
    
    signature = hmac.new(
        JWT_SECRET.encode('utf-8'),
        f"{header_b64}.{payload_b64}".encode('utf-8'),
        hashlib.sha256
    ).digest()
    signature_b64 = _base64url_encode(signature)
    
    return f"{header_b64}.{payload_b64}.{signature_b64}"


def decode_token(token):
    """解码并验证 JWT token"""
    try:
        parts = token.split('.')
        if len(parts) != 3:
            return None
        
        header_b64, payload_b64, signature_b64 = parts
        
        # 验证签名
        expected_signature = hmac.new(
            JWT_SECRET.encode('utf-8'),
            f"{header_b64}.{payload_b64}".encode('utf-8'),
            hashlib.sha256
        ).digest()
        
        actual_signature = _base64url_decode(signature_b64)
        if expected_signature != actual_signature:
            return None
        
        # 解析 payload
        payload = json.loads(_base64url_decode(payload_b64))
        
        # 检查过期时间
        if payload.get('exp', 0) < time.time():
            return None
        
        return payload
    except Exception:
        return None


def _base64url_encode(data):
    """Base64URL 编码"""
    import base64
    if isinstance(data, str):
        data = data.encode('utf-8')
    return base64.urlsafe_b64encode(data).rstrip(b'=').decode('utf-8')


def _base64url_decode(data):
    """Base64URL 解码"""
    import base64
    padding = 4 - len(data) % 4
    if padding != 4:
        data += '=' * padding
    return base64.urlsafe_b64decode(data)


def login_required(f):
    """登录验证装饰器"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        token = None
        
        # 从 Authorization header 获取 token
        auth_header = request.headers.get('Authorization', '')
        if auth_header.startswith('Bearer '):
            token = auth_header[7:]
        
        # 从请求参数获取 token（备选方案）
        if not token:
            token = request.args.get('token')
        
        if not token:
            return jsonify({"error": "未登录，请先登录"}), 401
        
        payload = decode_token(token)
        if not payload:
            return jsonify({"error": "token 无效或已过期"}), 401
        
        # 将用户信息注入到 request 中
        request.user_id = payload['user_id']
        request.username = payload['username']
        
        return f(*args, **kwargs)
    return decorated_function
