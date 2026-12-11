# GyaanSetu — Architecture & MongoDB Compatibility Guide

## 1. System Architecture Overview

GyaanSetu is organized into five domain-focused Django applications backed by MongoDB via `django-mongodb-backend` (`6.1.0`) and `pymongo` (`4.20.2`):

| App | Responsibility | Key Models |
|---|---|---|
| `accounts` | Custom `User` model, three-role authorization (`admin`, `teacher`, `student`), middleware, profiles, achievements | `User`, `StudentProfile`, `TeacherProfile`, `Achievement`, `UserAchievement` |
| `academics` | Subjects, Q&A discussions, faculty verification, comments, voting, bookmarks, leaderboards, analytics | `Subject`, `Question`, `Answer`, `Comment`, `Upvote`, `Bookmark`, `SubjectFollow` |
| `resources` | Study material library, file magic-byte & size validation, faculty approval queue, PDF.js reader | `NoteResource` |
| `notifications` | Event-driven internal alerts & read tracking | `Notification` |
| `core` | Public landing page, global search, moderation reports, announcements, audit logs, platform configuration | `Announcement`, `Report`, `ActivityLog`, `PlatformSetting` |

---

## 2. Database Relationship Diagram

```mermaid
erDiagram
    User ||--o| StudentProfile : "has_student_profile"
    User ||--o| TeacherProfile : "has_teacher_profile"
    User ||--o{ UserAchievement : "earns"
    Achievement ||--o{ UserAchievement : "awarded_in"
    User }o--o{ Subject : "assigned_teachers (M2M)"
    User ||--o{ SubjectFollow : "follows"
    Subject ||--o{ SubjectFollow : "followed_by"
    Subject ||--o{ Question : "contains"
    User ||--o{ Question : "asks"
    Question ||--o{ Answer : "receives"
    User ||--o{ Answer : "answers / verifies"
    Answer ||--o{ Comment : "has"
    User ||--o{ Comment : "writes"
    Subject ||--o{ NoteResource : "houses"
    User ||--o{ NoteResource : "uploads / verifies"
    User ||--o{ Upvote : "casts"
    User ||--o{ Bookmark : "saves"
    User ||--o{ Notification : "receives"
    User ||--o{ Report : "submits / reviews"
    User ||--o{ ActivityLog : "generates"
    User ||--o{ Announcement : "publishes"
```

---

## 3. MongoDB (`django-mongodb-backend`) ORM Compatibility Matrix

All primary keys use `django_mongodb_backend.fields.ObjectIdAutoField` (`_id` in MongoDB). During development and testing against MongoDB `8.3.7` and `django-mongodb-backend 6.1.0`, we validated every ORM feature and documented the exact behavior:

| Django ORM Feature | Status on `django-mongodb-backend` | GyaanSetu Implementation Strategy |
|---|---|---|
| `ForeignKey` & `OneToOneField` | **Supported** | Used across `StudentProfile`, `TeacherProfile`, `Question`, `Answer`, `Comment`, `NoteResource`, `Notification`, etc. |
| `ManyToManyField` | **Supported** | Used on `Subject.assigned_teachers`; queried via `subject.assigned_teachers.all()` and `user.assigned_subjects.all()`. |
| `select_related()` | **Supported** | Compiles to MongoDB `$lookup` stages. Used throughout Q&A lists, dashboards, and profiles to prevent N+1 queries. |
| `annotate(Count(...))` | **Supported** | Used in `academics/analytics.py` (`get_subject_statistics_orm`) and `academics/views.py` (`question_list_view` sorting by `most_answered`). |
| `aggregate(Sum, Avg)` | **Supported** | Used in `get_platform_aggregates_orm()` for total/average question views and study material downloads. |
| `unique_together` | **Supported** | Enforces uniqueness for `(user, target_type, target_id)` on `Upvote` and `Bookmark`, and `(user, subject)` on `SubjectFollow`. |
| `prefetch_related()` | **Not Supported** (`NotSupportedError`) | `django_mongodb_backend.compiler.SQLCompiler.check_query()` explicitly raises `NotSupportedError: QuerySet.prefetch_related() is not supported on MongoDB.` Replaced with `select_related()`, direct M2M queries, and `$lookup` pipelines. |
| `django.contrib.auth` / `contenttypes` `post_migrate` | **Incompatible (`AutoField` / `int(ObjectId)`)** | `django.contrib.contenttypes`, `Permission`, and `django.contrib.admin` assume integer `AutoField` PKs. GyaanSetu implements a clean custom `AbstractBaseUser` (`accounts.User`), session `AuthenticationMiddleware`, and `RoleSecurityMiddleware` with `ObjectIdAutoField`. |
| Multi-stage date bucketing & cross-collection `$lookup` | **Native PyMongo Aggregation** | Implemented directly via PyMongo `db[collection].aggregate([...])` in `academics/analytics.py` (`get_most_active_teachers`, `get_monthly_activity_series`). |

---

## 4. Security & Integrity Controls

1. **Zero Public Teacher/Admin Registration**: Only Administrators can provision Student and Faculty accounts; initial Admin creation uses `python manage.py create_admin` (interactive or `GYAANSETU_ADMIN_PASSWORD` env var — zero hardcoded passwords).
2. **Defense-in-Depth Role Authorization**: Enforced both at middleware level (`accounts.middleware.RoleSecurityMiddleware`) and view decorator level (`@admin_required`, `@teacher_required`, `@student_required`, `@faculty_or_admin_required`).
3. **Object-Level Ownership Checks**: Only the question owner can accept an answer; only faculty/admin can verify answers or approve resources; users cannot upvote their own contributions; duplicate votes are blocked.
4. **Upload Security**: `resources/validators.py` enforces size limits, blocks dangerous extensions, verifies actual file magic bytes (`%PDF-`, `PK`, rejecting `MZ`/`ELF`/`#!`), and generates UUID filenames to prevent path traversal.
5. **XSS & Session Integrity**: Markdown input is HTML-escaped prior to Markdown rendering (`render_markdown` filter); question view counts use bounded session tracking (`request.session['viewed_questions']`).
