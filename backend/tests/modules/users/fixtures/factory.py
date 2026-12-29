from passlib.context import CryptContext
from sqlalchemy.ext.asyncio import AsyncSession

from tests.helpers.functions import random_string
from tests.modules.users.fixtures.models_dto import CreateUserFixtureDTO
from src.modules.users.models import AccountType, User, UserRole
from src.modules.users.models_dto import UserDTO

def _get_hash_password(crypto_context: CryptContext, password: str) -> str:
    return crypto_context.hash(password)

async def create_user_factory(
    session_db: AsyncSession,
    crypto_context: CryptContext,
    new_user: CreateUserFixtureDTO = CreateUserFixtureDTO(),
) -> UserDTO:
    user = User(
        email=random_string() + "@mail.com" if new_user.email is None else new_user.email,
        username=random_string() if new_user.username is None else new_user.username,
        role=new_user.role if new_user.role else UserRole.USER,
        account_type=AccountType.B2C if new_user.account_type is None else new_user.account_type,
        is_active=True if new_user.is_active is None else new_user.is_active,
        hashed_password=_get_hash_password(
            crypto_context=crypto_context,
            password=random_string() if new_user.password is None else new_user.password
        ),
        full_name=new_user.full_name,
        phone=new_user.phone,
        default_country_code=new_user.default_country_code,
        default_city=new_user.default_city,
        default_postal_code=new_user.default_postal_code,
        default_street=new_user.default_street,
        preferred_language=new_user.preferred_language,
        company_name=new_user.company_name,
        vat_id=new_user.vat_id,
        company_phone=new_user.company_phone,
        company_website=new_user.company_website,
        company_info=new_user.company_info,
        email_verified=False if new_user.email_verified is None else new_user.email_verified,
    )
    session_db.add(user)
    await session_db.commit()
    await session_db.refresh(user)

    return UserDTO.model_validate(user)
