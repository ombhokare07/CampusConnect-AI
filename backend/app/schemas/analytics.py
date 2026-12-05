from datetime import date
from pydantic import BaseModel


class MetricResponse(BaseModel):
    total_announcements: int
    new_announcements: int
    active_internships: int
    upcoming_deadlines: int
    upcoming_events: int
    important_notices: int


class CountPoint(BaseModel):
    name: str
    count: int


class TrendPoint(BaseModel):
    date: date
    count: int


class AnalyticsOverviewResponse(BaseModel):
    metrics: MetricResponse
    category_distribution: list[CountPoint]
    source_activity: list[CountPoint]
    announcement_trend: list[TrendPoint]
