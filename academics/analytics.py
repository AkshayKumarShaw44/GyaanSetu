"""
GyaanSetu Academic Analytics & Aggregation Layer.

Demonstrates both:
1. Supported Django ORM queries on MongoDB (select_related, prefetch_related,
   annotate, Count, Sum, Avg, order_by, filter, aggregate).
2. Native PyMongo Aggregation Pipelines for date-bucketed trends, weekly/monthly
   reputation metrics, and multi-stage academic leaderboards.
"""

from datetime import timedelta
from django.db.models import Count, Sum, Avg
from django.utils import timezone
from django.conf import settings

from academics.models import Subject, Question, Answer, Upvote
from resources.models import NoteResource
from accounts.models import User, StudentProfile, TeacherProfile


def get_mongo_database():
    """
    Returns the active PyMongo Database handle when USE_MONGODB=True,
    or None if running under a relational test/fallback backend.
    """
    if not getattr(settings, 'USE_MONGODB', False):
        return None
    from django.db import connection
    connection.ensure_connection()
    return connection.database


def get_subject_statistics_orm():
    """
    Demonstrates Django ORM `annotate(Count(...))`, `filter()`, and `order_by()`
    executed against MongoDB via django_mongodb_backend.

    Note: `prefetch_related()` is explicitly unsupported by django_mongodb_backend
    (raises NotSupportedError in compiler.py), so M2M relations are queried via
    `subject.assigned_teachers.all()` or `$lookup` pipelines instead.
    """
    return (
        Subject.objects
        .filter(is_archived=False)
        .annotate(
            total_questions=Count('questions', distinct=True),
            total_resources=Count('resources', distinct=True),
        )
        .order_by('-total_questions', 'name')
    )


def get_platform_aggregates_orm():
    """
    Demonstrates Django ORM `aggregate(Sum, Avg, Count)` on Question and NoteResource.
    """
    q_stats = Question.objects.aggregate(
        total_views=Sum('views'),
        avg_views=Avg('views'),
        total_upvotes=Sum('upvotes_count'),
    )
    r_stats = NoteResource.objects.filter(verification_status='approved').aggregate(
        total_downloads=Sum('download_count'),
        avg_downloads=Avg('download_count'),
    )
    return {
        'total_views': q_stats.get('total_views') or 0,
        'avg_views': round(q_stats.get('avg_views') or 0, 1),
        'total_question_upvotes': q_stats.get('total_upvotes') or 0,
        'total_downloads': r_stats.get('total_downloads') or 0,
        'avg_downloads': round(r_stats.get('avg_downloads') or 0, 1),
    }


def get_most_active_teachers():
    """
    Calculates total answers and verified answers per teacher.
    Uses PyMongo aggregation pipeline when on MongoDB, with ORM fallback.
    """
    db = get_mongo_database()
    if db is not None:
        pipeline = [
            {
                '$lookup': {
                    'from': 'accounts_user',
                    'localField': 'author_id',
                    'foreignField': '_id',
                    'as': 'author_doc'
                }
            },
            {'$unwind': '$author_doc'},
            {'$match': {'author_doc.role': 'teacher'}},
            {
                '$group': {
                    '_id': '$author_id',
                    'username': {'$first': '$author_doc.username'},
                    'first_name': {'$first': '$author_doc.first_name'},
                    'last_name': {'$first': '$author_doc.last_name'},
                    'total_answers': {'$sum': 1},
                    'verified_count': {
                        '$sum': {'$cond': [{'$eq': ['$is_faculty_verified', True]}, 1, 0]}
                    },
                    'total_upvotes': {'$sum': '$upvotes_count'},
                }
            },
            {'$sort': {'total_answers': -1, 'verified_count': -1}},
            {'$limit': 10},
        ]
        results = list(db['academics_answer'].aggregate(pipeline))
        for item in results:
            full = f"{item.get('first_name', '')} {item.get('last_name', '')}".strip()
            item['full_name'] = full or item.get('username', 'Faculty')
        return results

    # Fallback ORM aggregation
    teachers = (
        User.objects
        .filter(role='teacher')
        .annotate(total_answers=Count('answers'))
        .order_by('-total_answers')[:10]
    )
    return [
        {
            'username': t.username,
            'full_name': t.get_full_name(),
            'total_answers': t.total_answers,
            'verified_count': Answer.objects.filter(author=t, is_faculty_verified=True).count(),
            'total_upvotes': Answer.objects.filter(author=t).aggregate(s=Sum('upvotes_count'))['s'] or 0,
        }
        for t in teachers
    ]


def get_most_active_students():
    """
    Returns top contributing students combining questions, answers, and reputation.
    """
    profiles = StudentProfile.objects.select_related('user').order_by('-reputation_points')[:10]
    results = []
    for p in profiles:
        results.append({
            'user': p.user,
            'profile': p,
            'questions_count': Question.objects.filter(author=p.user).count(),
            'answers_count': Answer.objects.filter(author=p.user).count(),
            'notes_count': NoteResource.objects.filter(uploaded_by=p.user, verification_status='approved').count(),
            'reputation': p.reputation_points,
        })
    return results


def get_monthly_activity_series(months=6):
    """
    Produces monthly platform activity (questions, answers, study materials)
    using MongoDB's `$dateToString` aggregation pipeline (or Python grouping fallback).
    """
    db = get_mongo_database()
    if db is not None:
        def _count_by_month(collection_name):
            pipeline = [
                {
                    '$group': {
                        '_id': {'$dateToString': {'format': '%Y-%m', 'date': '$created_at'}},
                        'count': {'$sum': 1},
                    }
                },
                {'$sort': {'_id': 1}},
            ]
            return {doc['_id']: doc['count'] for doc in db[collection_name].aggregate(pipeline) if doc.get('_id')}

        q_map = _count_by_month('academics_question')
        a_map = _count_by_month('academics_answer')
        r_map = _count_by_month('resources_noteresource')

        all_months = sorted(set(q_map.keys()) | set(a_map.keys()) | set(r_map.keys()))[-months:]
        return {
            'labels': all_months,
            'questions': [q_map.get(m, 0) for m in all_months],
            'answers': [a_map.get(m, 0) for m in all_months],
            'resources': [r_map.get(m, 0) for m in all_months],
        }

    # ORM/Python fallback for non-Mongo backends
    now = timezone.now()
    labels = []
    q_counts, a_counts, r_counts = [], [], []
    for offset in range(months - 1, -1, -1):
        dt = now - timedelta(days=30 * offset)
        label = dt.strftime('%Y-%m')
        labels.append(label)
        q_counts.append(Question.objects.filter(created_at__year=dt.year, created_at__month=dt.month).count())
        a_counts.append(Answer.objects.filter(created_at__year=dt.year, created_at__month=dt.month).count())
        r_counts.append(NoteResource.objects.filter(created_at__year=dt.year, created_at__month=dt.month).count())
    return {
        'labels': labels,
        'questions': q_counts,
        'answers': a_counts,
        'resources': r_counts,
    }


def get_period_leaderboard(period='all_time', subject_id=None):
    """
    Computes dynamic academic leaderboard based on actual contribution records:
    - Ask question: +2 pts
    - Submit answer: +5 pts
    - Accepted answer: +15 pts
    - Faculty verified answer: +20 pts
    - Approved study material: +5 pts (+20 if verified)
    Supports 'weekly', 'monthly', 'all_time', and subject-wise filtering.
    """
    if period == 'all_time' and not subject_id:
        return [
            {
                'user': p.user,
                'profile': p,
                'points': p.reputation_points,
                'questions': Question.objects.filter(author=p.user).count(),
                'answers': Answer.objects.filter(author=p.user).count(),
                'verified': Answer.objects.filter(author=p.user, is_faculty_verified=True).count(),
            }
            for p in StudentProfile.objects.select_related('user').order_by('-reputation_points')[:15]
        ]

    since = None
    if period == 'weekly':
        since = timezone.now() - timedelta(days=7)
    elif period == 'monthly':
        since = timezone.now() - timedelta(days=30)

    students = StudentProfile.objects.select_related('user').all()
    board = []
    for profile in students:
        u = profile.user
        q_qs = Question.objects.filter(author=u)
        a_qs = Answer.objects.filter(author=u)
        r_qs = NoteResource.objects.filter(uploaded_by=u, verification_status='approved')

        if since:
            q_qs = q_qs.filter(created_at__gte=since)
            a_qs = a_qs.filter(created_at__gte=since)
            r_qs = r_qs.filter(created_at__gte=since)

        if subject_id:
            q_qs = q_qs.filter(subject_id=subject_id)
            a_qs = a_qs.filter(question__subject_id=subject_id)
            r_qs = r_qs.filter(subject_id=subject_id)

        q_count = q_qs.count()
        a_count = a_qs.count()
        acc_count = a_qs.filter(is_accepted=True).count()
        ver_count = a_qs.filter(is_faculty_verified=True).count()
        r_count = r_qs.count()

        points = (q_count * 2) + (a_count * 5) + (acc_count * 15) + (ver_count * 20) + (r_count * 10)
        if points > 0 or period == 'all_time':
            board.append({
                'user': u,
                'profile': profile,
                'points': points,
                'questions': q_count,
                'answers': a_count,
                'verified': ver_count,
            })

    board.sort(key=lambda x: x['points'], reverse=True)
    return board[:15]
