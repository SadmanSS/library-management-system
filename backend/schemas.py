from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator


class BookCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    author: str = Field(min_length=1, max_length=255)
    isbn: str = Field(min_length=1, max_length=20)
    category: str = Field(min_length=1, max_length=500)
    description: str | None = Field(default=None, max_length=2000)
    total_copies: int = Field(ge=0)
    available_copies: int | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def validate_copy_counts(self):
        if self.available_copies is not None and self.available_copies > self.total_copies:
            raise ValueError("available_copies cannot exceed total_copies")
        return self


class BookRead(BookCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int
    cover_image_url: str | None = None
    available_copies: int
    created_at: datetime
    updated_at: datetime


class BorrowingCreate(BaseModel):
    book_id: int
    borrower_name: str = Field(min_length=1, max_length=255)
    borrower_contact: str = Field(min_length=1, max_length=255)
    due_date: date


class BorrowingRead(BorrowingCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: str | None = None
    borrowed_at: datetime
    return_date: datetime | None
    status: str


class RegisterRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=1, max_length=255)
    phone: str = Field(min_length=3, max_length=50)


class LoginRequest(BaseModel):
    email: str
    password: str


class RefreshRequest(BaseModel):
    refresh_token: str | None = None


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class PasswordResetRequest(BaseModel):
    email: str
    redirect_to: str | None = None


class ProfileRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    auth_user_id: str
    email: str
    full_name: str | None
    phone: str | None = None
    avatar_url: str | None = None
    role: str
    is_banned: bool = False
    ban_reason: str | None = None
    banned_at: datetime | None = None
    created_at: datetime | None = None


class ProfileUpdate(BaseModel):
    full_name: str | None = Field(default=None, max_length=255)
    phone: str | None = Field(default=None, max_length=50)
    avatar_url: str | None = Field(default=None, max_length=2048)


class RoleUpdate(BaseModel):
    role: str = Field(pattern="^(member|librarian|admin)$")


class BanRequest(BaseModel):
    reason: str = Field(min_length=1, max_length=500)


class BulkUserIdsRequest(BaseModel):
    user_ids: list[str] = Field(min_length=1)
    reason: str | None = Field(default=None, max_length=500)


class BulkIntIdsRequest(BaseModel):
    ids: list[int] = Field(min_length=1)


class UserSession(BaseModel):
    id: str
    device_name: str
    device_type: str = "Laptop"
    browser: str
    os: str
    ip_address: str | None = None
    last_active: str
    is_current: bool = False


class GroupCreate(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    description: str | None = Field(default=None, max_length=1000)


class GroupUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    description: str | None = Field(default=None, max_length=1000)


class GroupMemberAdd(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    can_create: bool = True
    can_update: bool = False
    can_assign: bool = False


class GroupMemberUpdate(BaseModel):
    can_create: bool
    can_update: bool
    can_assign: bool


class GroupMemberRead(BaseModel):
    id: int
    user_id: str
    email: str
    full_name: str | None = None
    can_create: bool
    can_update: bool
    can_assign: bool
    joined_at: datetime


class GroupBookCreate(BaseModel):
    book_id: int
    notes: str | None = Field(default=None, max_length=1000)
    status: str = Field(default="to_read", pattern="^(to_read|reading|completed)$")
    assigned_to_id: str | None = None


class GroupBookUpdate(BaseModel):
    notes: str | None = Field(default=None, max_length=1000)
    status: str | None = Field(default=None, pattern="^(to_read|reading|completed)$")


class GroupBookAssign(BaseModel):
    assigned_to_id: str | None = None


class GroupBookRead(BaseModel):
    id: int
    group_id: int
    book_id: int
    book_title: str
    book_author: str
    notes: str | None = None
    status: str
    created_by_id: str
    created_by_name: str | None = None
    assigned_to_id: str | None = None
    assigned_to_name: str | None = None
    created_at: datetime
    updated_at: datetime


class GroupSummary(BaseModel):
    id: int
    name: str
    description: str | None = None
    owner_id: str
    owner_name: str | None = None
    member_count: int
    item_count: int
    is_owner: bool
    my_permissions: dict[str, bool]
    created_at: datetime


class GroupDetail(GroupSummary):
    members: list[GroupMemberRead]
    items: list[GroupBookRead]


class AuditLogRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    event_type: str
    actor_id: str | None = None
    actor_email: str | None = None
    target_type: str | None = None
    target_id: str | None = None
    ip_address: str | None = None
    browser: str | None = None
    details: str | None = None
    created_at: datetime
