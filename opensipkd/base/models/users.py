import logging
from datetime import datetime, timezone
from typing import List

from deform import schema
import sqlalchemy as sa
from pyramid.authorization import ALL_PERMISSIONS, Allow, Authenticated

# from sqlalchemy import TIMESTAMP
from sqlalchemy import Column, DateTime, Integer, SmallInteger, String, inspect
from sqlalchemy.orm import Mapped, backref, declared_attr, relationship
from ziggurat_foundations import ziggurat_model_init
from ziggurat_foundations.models.base import BaseModel
from ziggurat_foundations.models.external_identity import ExternalIdentityMixin
from ziggurat_foundations.models.group import GroupMixin
from ziggurat_foundations.models.group_permission import GroupPermissionMixin
from ziggurat_foundations.models.group_resource_permission import (
    GroupResourcePermissionMixin,
)
from ziggurat_foundations.models.resource import ResourceMixin
from ziggurat_foundations.models.services.user import UserService
from ziggurat_foundations.models.user import UserMixin
from ziggurat_foundations.models.user_group import UserGroupMixin
from ziggurat_foundations.models.user_permission import UserPermissionMixin
from ziggurat_foundations.models.user_resource_permission import (
    UserResourcePermissionMixin,
)

from opensipkd.tools import as_timezone

from .base import TABLE_ARGS, CommonModel, DBSession, DefaultModel
from .meta import Base

log = logging.getLogger(__name__)


class ForceUTCDatetime(sa.TypeDecorator):
    """Ensures datetimes are timezone-aware UTC objects across both DBs."""

    impl = sa.TIMESTAMP(timezone=True)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is not None:
            if value.tzinfo is None:
                # Interpret naive datetime as UTC or handle according to business logic
                value = value.replace(tzinfo=timezone.utc)
            else:
                # Convert any other timezone directly to UTC
                value = value.astimezone(timezone.utc)
        return value

    def process_result_value(self, value, dialect):
        if value is not None and value.tzinfo is None:
            # Force the Python object to be aware if Oracle stripped the offset
            return value.replace(tzinfo=timezone.utc)
        return value


class _Resource(ResourceMixin, CommonModel):
    @declared_attr
    def groups(self):
        """returns all groups that have permissions for this resource"""
        schema = self.get_schema()  # Get the schema name for this model
        return sa.orm.relationship(
            "Group",
            secondary=f"{schema}.groups_resources_permissions",
            primaryjoin="Resource.resource_id == GroupResourcePermission.resource_id",
            secondaryjoin="Group.id == GroupResourcePermission.group_id",
            passive_deletes=True,
            passive_updates=True,
            overlaps="groups,resource_permissions,group_permissions",
        )

    @declared_attr
    def users(self):
        """returns all users that have permissions for this resource"""
        return sa.orm.relationship(
            "User",
            secondary=f"{self.get_schema()}.users_resources_permissions",
            primaryjoin="Resource.resource_id == UserResourcePermission.resource_id",
            secondaryjoin="User.id == UserResourcePermission.user_id",
            passive_deletes=True,
            passive_updates=True,
            overlaps="user_permissions",
        )

    @declared_attr
    def parent_id(self):
        return sa.Column(
            sa.Integer(),
            sa.ForeignKey(
                f"{self.get_schema()}.resources.resource_id",
                onupdate="CASCADE",
                ondelete="SET NULL",
            ),
        )

    @declared_attr
    def owner_group_id(self):
        return sa.Column(
            sa.Integer,
            sa.ForeignKey(
                f"{self.get_schema()}.groups.id",
                onupdate="CASCADE",
                ondelete="SET NULL",
            ),
            index=True,
        )

    @declared_attr
    def owner_user_id(self):
        return sa.Column(
            sa.Integer,
            sa.ForeignKey(
                f"{self.get_schema()}.users.id", onupdate="CASCADE", ondelete="SET NULL"
            ),
            index=True,
        )


class Resource(_Resource, Base):
    db_session = DBSession
    __table_args__ = TABLE_ARGS


class _UserGroup(UserGroupMixin, CommonModel):
    __table_args__ = TABLE_ARGS

    @declared_attr
    def group_id(self):
        return sa.Column(
            sa.Integer,
            sa.ForeignKey(
                f"{self.get_schema()}.groups.id", onupdate="CASCADE", ondelete="CASCADE"
            ),
            primary_key=True,
        )

    @declared_attr
    def user_id(self):
        return sa.Column(
            sa.Integer,
            sa.ForeignKey(
                f"{self.get_schema()}.users.id", onupdate="CASCADE", ondelete="CASCADE"
            ),
            primary_key=True,
        )

    @classmethod
    def _get_by_user(cls, user):
        return cls.db_session.query(cls).filter_by(user_id=user.id).all()

    @classmethod
    def query(cls):
        return cls.db_session.query(cls)

    @classmethod
    def get_by_user(cls, user):
        groups = []
        for g in cls._get_by_user(user):
            groups.append(g.group_id)
        return groups


class UserGroup(_UserGroup, Base):
    __table_args__ = TABLE_ARGS
    __tablename__ = "users_groups"


class _Group(GroupMixin, CommonModel):
    __table_args__ = TABLE_ARGS
    member_count = Column(Integer, nullable=True, default=0)

    @declared_attr
    def users(self):
        """relationship for users belonging to this group"""
        return sa.orm.relationship(
            "User",
            secondary=f"{self.get_schema()}.users_groups",
            order_by="User.user_name",
            passive_deletes=True,
            passive_updates=True,
            backref="groups",
        )

    # dynamic property - useful
    @declared_attr
    def users_dynamic(self):
        """dynamic relationship for users belonging to this group
        one can use filter"""
        return sa.orm.relationship(
            "User",
            secondary=f"{self.get_schema()}.users_groups",
            order_by="User.user_name",
            lazy="dynamic",
            overlaps="groups,users",
        )

    @classmethod
    def query_group_name(cls, group_name):
        return cls.db_session.query(cls).filter_by(group_name=group_name)


class Group(_Group, Base, DefaultModel):
    pass

class UserModel(UserMixin, DefaultModel):
    def _get_password(self):
            return self._password
    
    def _set_password(self, password):
        self._password = UserService.set_password(self, password)

    password = property(_get_password, _set_password)

    def last_login_date_tz(self):
        return as_timezone(self.last_login_date)

    def registered_date_tz(self):
        return as_timezone(self.registered_date)

    def nice_username(self):
        return self.user_name or self.email

    def kode(self):
        pass

    # @classmethod
    # def query(cls):
    #     return cls.db_session.query(cls)

    @classmethod
    def get_by_email(cls, email):
        return cls.db_session.query(cls).filter_by(email=email).first()

    @classmethod
    def get_by_name(cls, name):
        return cls.db_session.query(cls).filter_by(user_name=name).first()

    @classmethod
    def get_by_identity(cls, identity):
        if identity.find("@") > -1:
            return cls.get_by_email(identity)
        return cls.get_by_name(identity)

    @classmethod
    def get_by_token(cls, token):
        return cls.db_session.query(cls).filter_by(security_code=token)

    @classmethod
    def query_register(cls):
        return cls.query_from(
            columns=[cls.email, cls.user_name, cls.registered_date, cls.last_login_date]
        )

    @classmethod
    def query_list(cls):
        return cls.db_session.query(cls.id, cls.user_name).order_by(cls.user_name)

    @classmethod
    def get_list(cls):
        qry = cls.query_list()
        return qry.all()

    def get_permissions(self):
        groups = UserGroup.get_by_user(self)
        perm_names = []
        for g in groups:
            group_permissions = (
                DBSession.query(GroupPermission).filter_by(group_id=g).all()
            )
            for gp in group_permissions:
                if gp.perm_name not in perm_names:
                    perm_names.append(gp.perm_name)
        return perm_names
     
class _User(UserModel, UserMixin, BaseModel, CommonModel):
    db_session = None
    __table_args__ = TABLE_ARGS

    last_login_date = Column(DateTime(timezone=True), nullable=True)
    registered_date = Column(
        DateTime(timezone=True), nullable=False, default=datetime.utcnow
    )
    # security_code_date = Column(DateTime(timezone=True),
    #                             default=datetime(2000, 1, 1,
    #                                              tzinfo=pytz.timezone(
    #                                                  'Asia/Jakarta')),
    #                             server_default="2000-01-01 01:01+7",
    #                             )
    # security_code_date = Column(TIMESTAMP(timezone=True))
    security_code_date = Column(ForceUTCDatetime)
    api_key = Column(String(256))
    partner_id = Column(Integer)  # , ForeignKey(Partner.id))
    company_id = Column(Integer)  # , ForeignKey(Partner.id))
    session_id = Column(String(256))
    multi_device = Column(SmallInteger)
    # partners = relationship(Partner, backref=backref('users'))


    @classmethod
    def get_by_objek(cls, user: object):
        """Berguna jika user berbeda database dengan database session.
        Misal user dari database opensipkd.base.models.users.User"""
        if not user:
            raise Exception("Parameter user is None")

        resp = User.get_by_email(user.email)
        if not resp:
            resp = User.get_by_name(user.user_name)
        return resp

    @classmethod
    def get_by_request(cls, request_user: object):
        """Berguna jika user berbeda database dengan database session.
        Misal user dari database opensipkd.base.models.users.User"""
        return cls.get_by_objek(request_user)

    # @classmethod
    # def get_departemen_id(cls, user_id):
    #     partner = Partner.query_user_id(user_id).first()
    #     return partner and partner.departemen and partner.departemen.id or None
    #
    # @classmethod
    # def get_departemen_kd(cls, user_id):
    #     partner = Partner.query_user_id(user_id).first()
    #     return partner and partner.departemen and partner.departemen.kode or None
    #
    # @classmethod
    # def get_departemen_id(cls, user_id):
    #     partner = Partner.query_user_id(user_id).first()
    #     return partner and partner.departemen and partner.departemen.id or None
    #
    # @classmethod
    # def get_departemen_nm(cls, user_id):
    #     partner = Partner.query_user_id(user_id).first()
    #     return partner and partner.departemen and partner.departemen.nama or None

    # @classmethod
    # def get_list_by_departemen(cls, departemen_id):
    #     rows = cls.db_session.query(User.id, Partner.nama) \
    #         .join(Partner, User.id == Partner.user_id) \
    #         .filter(Partner.departemen_id == departemen_id).all()
    #     result = list(((row[0], row[1]) for row in rows))
    #     result.insert(0, (0, "All"))
    #     return result
    # @declared_attr
    # def departemens(self) -> Mapped[List["Departemen"]]:
    #     return relationship(
    #         secondary=f"{self.get_schema()}.users_departemen",
    #         back_populates="users"
    #     )


class User(_User, DefaultModel, Base):
    db_session = DBSession
    _password = None
    __table_args__ = TABLE_ARGS
    departemens: Mapped[List["Departemen"]] = relationship(
        secondary=f"{TABLE_ARGS['schema']}.users_departemen", back_populates="users"
    )

    def groups_dynamic(self):
        """returns dynamic relationship for groups - allowing for
        filtering of data"""
        schema = self.get_schema()

        sec_name = f"{schema}.users_groups" if schema else "users_groups"
        grp_name = f"{schema}.groups" if schema else "groups"
        secondary_table = self.metadata.tables.get(sec_name)
        group_table = self.metadata.tables.get(grp_name)
        if secondary_table is None:
            raise RuntimeError(f"Table '{sec_name}' not found in metadata.")
        if group_table is None:
            raise RuntimeError(f"Table '{grp_name}' not found in metadata.")
        return sa.orm.relationship(
            "Group",
            secondary=secondary_table,
            primaryjoin=lambda: self.__table__.c.id == secondary_table.c.user_id,
            secondaryjoin=lambda: secondary_table.c.group_id == group_table.c.id,
            lazy="dynamic",
            passive_deletes=True,
            passive_updates=True,
            overlaps="groups,users,users_dynamic",
        )

    def get_groups(self):
        return self.user_group.get_by_user(self)


class _Permission(DefaultModel):
    __tablename__ = "permissions"
    __table_args__ = TABLE_ARGS
    id = Column(Integer, primary_key=True)
    perm_name = Column(String(64), nullable=False, unique=True)
    description = Column(String(64), nullable=False, unique=True)


class Permission(Base, _Permission):
    db_session = DBSession


class _GroupPermission(GroupPermissionMixin, CommonModel):
    __table_args__ = (
        sa.PrimaryKeyConstraint("group_id", "perm_name", name="pk_groups_permissions"),
    )

    @declared_attr
    def group_id(self):
        return sa.Column(
            sa.Integer(),
            sa.ForeignKey(
                f"{self.get_schema()}.groups.id", onupdate="CASCADE", ondelete="CASCADE"
            ),
            primary_key=True,
        )


class GroupPermission(_GroupPermission, Base):
    db_session = DBSession
    _constraints = [
        arg for arg in _GroupPermission.__table_args__ if not isinstance(arg, dict)
    ]
    __table_args__ = tuple(_constraints + [TABLE_ARGS])


class _GroupResourcePermission(GroupResourcePermissionMixin, CommonModel):
    __table_args__ = (
        sa.PrimaryKeyConstraint(
            "group_id",
            "resource_id",
            "perm_name",
            name="pk_group_resources_permissions",
        ),
        # {"mysql_engine": "InnoDB", "mysql_charset": "utf8"},
    )

    @declared_attr
    def resource_id(self):
        return sa.Column(
            sa.Integer(),
            sa.ForeignKey(
                f"{self.get_schema()}.resources.resource_id",
                onupdate="CASCADE",
                ondelete="CASCADE",
            ),
            # primary_key=True,
            autoincrement=False,
        )

    @declared_attr
    def group_id(self):
        return sa.Column(
            sa.Integer(),  # Perbaikan sa.Integer tanpa tanda kurung juga boleh
            sa.ForeignKey(
                f"{self.get_schema()}.groups.id", onupdate="CASCADE", ondelete="CASCADE"
            ),
            # primary_key=True,
        )


class GroupResourcePermission(_GroupResourcePermission, Base):
    """Nothing todo"""

    db_session = DBSession
    _constraints = [
        arg
        for arg in _GroupResourcePermission.__table_args__
        if not isinstance(arg, dict)
    ]
    __table_args__ = tuple(_constraints + [TABLE_ARGS])


class _UserPermission(UserPermissionMixin, CommonModel):
    __table_args__ = (
        sa.PrimaryKeyConstraint("user_id", "perm_name", name="pk_users_permissions"),
        # {"mysql_engine": "InnoDB", "mysql_charset": "utf8"},
    )

    @declared_attr
    def user_id(self):
        return sa.Column(
            sa.Integer,
            sa.ForeignKey(
                f"{self.get_schema()}.users.id", onupdate="CASCADE", ondelete="CASCADE"
            ),
            primary_key=True,
        )


class UserPermission(_UserPermission, Base):
    db_session = DBSession
    _constraints = [
        arg for arg in _UserPermission.__table_args__ if not isinstance(arg, dict)
    ]
    __table_args__ = tuple(_constraints + [TABLE_ARGS])


class _UserResourcePermission(UserResourcePermissionMixin, CommonModel):
    __table_args__ = (
        sa.PrimaryKeyConstraint(
            "user_id",
            "resource_id",
            "perm_name",
            name="pk_users_resources_permissions ",
        ),
    )

    @declared_attr
    def resource_id(self):
        return sa.Column(
            sa.Integer(),
            sa.ForeignKey(
                f"{self.get_schema()}.resources.resource_id",
                onupdate="CASCADE",
                ondelete="CASCADE",
            ),
            primary_key=True,
            autoincrement=False,
        )

    @declared_attr
    def user_id(self):
        return sa.Column(
            sa.Integer,
            sa.ForeignKey(
                f"{self.get_schema()}.users.id", onupdate="CASCADE", ondelete="CASCADE"
            ),
            primary_key=True,
        )


class UserResourcePermission(_UserResourcePermission, Base):
    db_session = DBSession
    __table_args__ = TABLE_ARGS


class _ExternalIdentity(ExternalIdentityMixin, CommonModel):
    __table_args__ = (
        sa.PrimaryKeyConstraint(
            "external_id",
            "local_user_id",
            "provider_name",
            name="pk_external_identities",
        ),
        # {"mysql_engine": "InnoDB", "mysql_charset": "utf8"},
        TABLE_ARGS,
    )

    @declared_attr
    def local_user_id(self):
        return sa.Column(
            sa.Integer,
            sa.ForeignKey(
                f"{self.get_schema()}.users.id", onupdate="CASCADE", ondelete="CASCADE"
            ),
            primary_key=True,
        )

    db_session = DBSession

    @classmethod
    def query(cls):
        return cls.db_session.query(cls)

    @classmethod
    def query_user(cls, user):
        return cls.query().filter_by(local_user_id=user.id)

    @classmethod
    def external(cls, user):
        return cls.query_user(user).count() > 0


class ExternalIdentity(_ExternalIdentity, Base):
    db_session = DBSession
    user = relationship(User, backref=backref("external"))


# class GroupRoutePermission(Base, CommonModel):
#     __tablename__ = 'groups_routes_permissions'
#     __table_args__ = {'extend_existing': True, }
#     route_id = Column(Integer, ForeignKey("routes.id"), nullable=False, primary_key=True)
#     group_id = Column(Integer, ForeignKey("groups.id"), nullable=False, primary_key=True)
#     routes = relationship("Route", backref=backref('routepermission'))
#     groups = relationship("Group", backref=backref('grouppermission'))


# It is used when there is a web request.


class RootFactory:
    def __init__(self, request):
        if not request.authenticated_userid:
            self.__acl__ = [
                # (Allow, Everyone, 'view'),
            ]
            return

        gr = DBSession.query(Group).filter_by(group_name="Superuser").first()
        gr_id = gr and gr.id or 1
        self.__acl__ = [
            (Allow, f"group:{gr_id}", ALL_PERMISSIONS),
            (Allow, Authenticated, "view"),
        ]
        for gp in DBSession.query(GroupPermission):
            acl_name = f"group:{gp.group_id}"
            self.__acl__.append((Allow, acl_name, gp.perm_name))
        # log.debug(f"RootFactory ACL: {self.__acl__}")


def init_model():
    ziggurat_model_init(
        User,
        Group,
        UserGroup,
        GroupPermission,
        UserPermission,
        UserResourcePermission,
        GroupResourcePermission,
        Resource,
        ExternalIdentity,
        passwordmanager=None,
    )
