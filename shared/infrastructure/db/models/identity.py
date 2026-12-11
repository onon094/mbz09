"""v0.5 用户权限结构。仅 ORM，不提供登录或 RBAC 业务决策。"""

from sqlalchemy import CheckConstraint, ForeignKey, String
from sqlalchemy.orm import mapped_column

from shared.common.util.data import utc_now
from shared.common.util.ids import new_uuid
from shared.infrastructure.db.base import Base
from shared.infrastructure.db.types import UTCDateTime


class SysUser(Base):
    __tablename__ = "sys_user"
    user_id = mapped_column(String(36), primary_key=True, default=new_uuid)
    external_user_id = mapped_column(String(128), nullable=True, unique=True)
    username = mapped_column(String(100), nullable=False, unique=True)
    password_hash = mapped_column(String(255), nullable=True)
    display_name = mapped_column(String(100), nullable=True)
    phone = mapped_column(String(32), nullable=True)
    status = mapped_column(String(20), nullable=False, default="active")
    created_at = mapped_column(UTCDateTime(), nullable=False, default=utc_now)
    __table_args__ = (CheckConstraint("status IN ('active','disabled')", name="status"),)


class SysRole(Base):
    __tablename__ = "sys_role"
    role_id = mapped_column(String(36), primary_key=True, default=new_uuid)
    role_code = mapped_column(String(50), nullable=False, unique=True)
    role_name = mapped_column(String(100), nullable=False)


class SysUserRole(Base):
    __tablename__ = "sys_user_role"
    user_id = mapped_column(String(36), ForeignKey("sys_user.user_id"), primary_key=True)
    role_id = mapped_column(String(36), ForeignKey("sys_role.role_id"), primary_key=True)


class SysRolePermission(Base):
    __tablename__ = "sys_role_permission"
    role_id = mapped_column(String(36), ForeignKey("sys_role.role_id"), primary_key=True)
    permission_code = mapped_column(String(100), primary_key=True)
