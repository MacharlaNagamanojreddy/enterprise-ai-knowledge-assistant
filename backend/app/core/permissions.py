"""Role hierarchy and permissions for the company workspace.

Roles are ordered: each role has every permission of the roles below it.
Routes declare the permission they need (`require(Permission.X)`); services add
row-level rules on top (e.g. a Member may delete only documents they uploaded).
"""

import enum


class Role(str, enum.Enum):
    VIEWER = "viewer"
    MEMBER = "member"
    MANAGER = "manager"
    ADMIN = "admin"

    @property
    def level(self) -> int:
        return _LEVELS[self]

    def at_least(self, other: "Role") -> bool:
        return self.level >= other.level


_LEVELS = {Role.VIEWER: 10, Role.MEMBER: 20, Role.MANAGER: 30, Role.ADMIN: 40}


class Permission(str, enum.Enum):
    VIEW_CONTENT = "view_content"  # browse knowledge bases and documents
    CHAT = "chat"  # ask questions, own conversations
    UPLOAD_DOCUMENTS = "upload_documents"  # upload; manage own uploads
    MANAGE_ALL_DOCUMENTS = "manage_all_documents"  # delete/reprocess anyone's documents
    MANAGE_KNOWLEDGE_BASES = "manage_knowledge_bases"  # create, rename, delete KBs
    VIEW_INSIGHTS = "view_insights"  # answer analytics, knowledge gaps (anonymised)
    MANAGE_USERS = "manage_users"  # change roles, (de)activate accounts


MINIMUM_ROLE: dict[Permission, Role] = {
    Permission.VIEW_CONTENT: Role.VIEWER,
    Permission.CHAT: Role.VIEWER,
    Permission.UPLOAD_DOCUMENTS: Role.MEMBER,
    Permission.MANAGE_ALL_DOCUMENTS: Role.MANAGER,
    Permission.MANAGE_KNOWLEDGE_BASES: Role.MANAGER,
    Permission.VIEW_INSIGHTS: Role.MANAGER,
    Permission.MANAGE_USERS: Role.ADMIN,
}


def has_permission(role: Role, permission: Permission) -> bool:
    return role.at_least(MINIMUM_ROLE[permission])


def permissions_for(role: Role) -> list[Permission]:
    return [p for p in Permission if has_permission(role, p)]


ROLE_DESCRIPTIONS: dict[Role, str] = {
    Role.VIEWER: "Browse knowledge bases and documents, and ask questions.",
    Role.MEMBER: "Everything a Viewer can do, plus upload documents and manage their own uploads.",
    Role.MANAGER: "Everything a Member can do, plus create, rename and delete knowledge bases, "
    "manage any document and view usage insights.",
    Role.ADMIN: "Full access, including managing users and roles and the audit log.",
}
