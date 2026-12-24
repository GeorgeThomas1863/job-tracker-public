import asyncio

from pwdlib import PasswordHash

_hasher = PasswordHash.recommended()
_dummy_hash = _hasher.hash("unknown-account-dummy-password")


async def hash_password(password: str) -> str:
    return await asyncio.to_thread(_hasher.hash, password)


async def verify_password(password: str, password_hash: str | None) -> bool:
    return await asyncio.to_thread(_hasher.verify, password, password_hash or _dummy_hash)
