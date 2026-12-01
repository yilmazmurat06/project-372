from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

ID = Annotated[int, Field(gt=0)]
Money = Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=2)]
RequestType = Literal["LEAVE", "EXPENSE", "VEHICLE", "SOFTWARE"]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    @model_validator(mode="before")
    @classmethod
    def reject_nul(cls, data):
        # psqlODBC metni ilk NUL baytında sessizce keser; kayıt kullanıcının yazdığından farklı olur.
        if isinstance(data, dict) and any(isinstance(v, str) and "\x00" in v for v in data.values()):
            raise ValueError("Metin geçersiz bir karakter içeriyor.")
        return data


class LeaveCorrection(Input):
    reason: str = Field(min_length=5, max_length=1000)


class Leave(Input):
    leave_type_id: ID
    start_date: date
    end_date: date
    day_count: int = Field(gt=0, le=32767)

    @model_validator(mode="after")
    def dates(self):
        if self.end_date < self.start_date or self.day_count > (self.end_date - self.start_date).days + 1:
            raise ValueError("İzin tarihleri veya gün sayısı geçersiz.")
        return self


class Expense(Input):
    business_purpose: str = Field(min_length=1, max_length=255)
    trip_start: date | None = None
    trip_end: date | None = None

    @model_validator(mode="after")
    def dates(self):
        if self.trip_start and self.trip_end and self.trip_end < self.trip_start:
            raise ValueError("Seyahat bitişi başlangıçtan önce olamaz.")
        return self


class ExpenseItem(Input):
    category_id: ID
    spent_on: date
    merchant: str = Field(min_length=1, max_length=120)
    amount: Money
    currency_code: str = Field(default="TRY", pattern=r"^[A-Z]{3}$")
    description: str | None = Field(default=None, max_length=255)


class Vehicle(Input):
    start_at: AwareDatetime
    end_at: AwareDatetime
    destination: str = Field(min_length=1, max_length=150)
    purpose: str | None = Field(default=None, max_length=255)

    @model_validator(mode="after")
    def dates(self):
        if self.end_at <= self.start_at:
            raise ValueError("Araç bitişi başlangıçtan sonra olmalı.")
        return self


class Software(Input):
    product_id: ID
    # Lisanslar talep sahibine açılır (koltuk başına bir satır); üst sınır hatalı girişi engeller.
    seat_count: int = Field(gt=0, le=100)
    duration_months: int = Field(gt=0, le=120)
    justification: str | None = Field(default=None, max_length=10000)


class RequestInput(Input):
    request_type: RequestType
    title: str = Field(min_length=1, max_length=150)
    description: str | None = Field(default=None, max_length=10000)
    priority: Literal["LOW", "NORMAL", "HIGH"] = "NORMAL"
    project_id: ID | None = None
    leave: Leave | None = None
    expense: Expense | None = None
    vehicle: Vehicle | None = None
    software: Software | None = None

    @model_validator(mode="after")
    def subtype(self):
        present = [
            kind for kind in ("leave", "expense", "vehicle", "software") if getattr(self, kind) is not None
        ]
        if present != [self.request_type.lower()]:
            raise ValueError("Talep türüyle eşleşen tam bir alt kayıt gerekli.")
        return self


class Decision(Input):
    decision: Literal["APPROVED", "REJECTED", "REVISE"]
    comment: str | None = Field(default=None, max_length=500)
    vehicle_id: ID | None = None

    @model_validator(mode="after")
    def revision_needs_reason(self):
        if self.decision == "REVISE":
            if not self.comment:
                raise ValueError("Düzeltme istemek için neyin düzeltileceğini yazın.")
            if len(self.comment) > 480:
                raise ValueError("Düzeltme isteği en fazla 480 karakter olabilir.")
        return self


class Delegation(Input):
    delegate_id: ID
    start_date: date
    end_date: date
    request_type: RequestType | None = None
    reason: str | None = Field(default=None, max_length=255)

    @model_validator(mode="after")
    def dates(self):
        if self.end_date < self.start_date:
            raise ValueError("Vekâlet bitişi başlangıçtan önce olamaz.")
        return self


class Payment(Input):
    bank_ref: str = Field(min_length=1, max_length=60)


class Rating(Input):
    rating: int = Field(ge=1, le=5)
    comment: str | None = Field(default=None, max_length=255)


class Chat(Input):
    message: str = Field(min_length=1, max_length=4000)
