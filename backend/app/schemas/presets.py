from app.schemas.profile import ProfileFields


class Preset(ProfileFields):
    id: int
    name: str
    # 0 means that the preset covers every company.
    company_count: int
