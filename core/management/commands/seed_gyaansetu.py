import os
import secrets
from django.core.management.base import BaseCommand
from django.core.files.base import ContentFile
from django.utils import timezone

from accounts.models import User, StudentProfile, TeacherProfile, Achievement, UserAchievement
from academics.models import Subject, Question, Answer, Comment, Upvote, Bookmark, SubjectFollow
from resources.models import NoteResource
from notifications.models import Notification
from core.models import Announcement, ActivityLog, PlatformSetting


def build_sample_pdf(title: str, subtitle: str, body_lines: list[str]) -> bytes:
    """Generates a valid minimal PDF file with readable Helvetica text so PDF.js previews cleanly."""
    def esc(text: str) -> str:
        return text.replace('\\', '\\\\').replace('(', '\\(').replace(')', '\\)')

    stream_cmds = [
        "BT",
        "/F1 18 Tf",
        "50 750 Td",
        f"({esc(title)}) Tj",
        "/F1 11 Tf",
        "0 -24 Td",
        f"({esc(subtitle)}) Tj",
        "0 -28 Td",
    ]
    for line in body_lines:
        stream_cmds.append(f"({esc(line)}) Tj")
        stream_cmds.append("0 -18 Td")
    stream_cmds.append("ET")
    stream_data = "\n".join(stream_cmds).encode("latin-1", errors="replace")

    objs = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n",
        f"4 0 obj\n<< /Length {len(stream_data)} >>\nstream\n".encode("ascii") + stream_data + b"\nendstream\nendobj\n",
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
    ]

    pdf = bytearray(b"%PDF-1.4\n")
    offsets = []
    for obj in objs:
        offsets.append(len(pdf))
        pdf.extend(obj)

    xref_pos = len(pdf)
    pdf.extend(f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode("ascii"))
    for off in offsets:
        pdf.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    pdf.extend(f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii"))
    return bytes(pdf)


class Command(BaseCommand):
    help = "Populates GyaanSetu with realistic university demonstration data (subjects, faculty, students, Q&A, verified PDFs)."

    def add_arguments(self, parser):
        parser.add_argument(
            '--demo-password',
            type=str,
            default='',
            help='Optional password for demo student/faculty accounts (if omitted, generates random secure passwords).'
        )

    def handle(self, *args, **options):
        PlatformSetting.get_settings()
        demo_password = options['demo_password'] or secrets.token_urlsafe(10)

        # 1. Achievements
        achievements_data = [
            ('first_question', 'First Question', 'Asked your first academic question on GyaanSetu.', 'help-circle', 'navy', 2),
            ('first_answer', 'First Answer', 'Contributed your first explanation to help a peer.', 'message-square', 'teal', 5),
            ('problem_solver', 'Problem Solver', 'Had an answer accepted as the official solution.', 'check-circle-2', 'emerald', 15),
            ('knowledge_sharer', 'Knowledge Sharer', 'Shared approved study materials with the community.', 'book-open', 'amber', 20),
            ('faculty_verified_contributor', 'Faculty Verified Contributor', 'Earned faculty verification on a peer academic answer.', 'shield-check', 'teal', 30),
            ('academic_champion', 'Academic Champion', 'Reached 100+ academic reputation points.', 'trophy', 'amber', 100),
        ]
        ach_map = {}
        for code, title, desc, icon, color, pts in achievements_data:
            ach, _ = Achievement.objects.get_or_create(
                code=code,
                defaults={'title': title, 'description': desc, 'icon': icon, 'badge_color': color, 'points_required': pts}
            )
            ach_map[code] = ach

        # 2. Faculty Members
        faculty_specs = [
            ('dr.ananya.roy', 'ananya.roy@gyaansetu.ac.in', 'Ananya', 'Roy', 'FAC-CSE-101', 'Computer Science & Engineering', 'Professor', 'Block A, Cabin 204'),
            ('prof.rajesh.kulkarni', 'rajesh.kulkarni@gyaansetu.ac.in', 'Rajesh', 'Kulkarni', 'FAC-CSE-108', 'Computer Science & Engineering', 'Associate Professor', 'Block A, Cabin 310'),
            ('dr.meera.nair', 'meera.nair@gyaansetu.ac.in', 'Meera', 'Nair', 'FAC-ECE-202', 'Electronics & Communication', 'Professor', 'Block C, Cabin 105'),
        ]
        teachers = []
        for uname, email, fn, ln, fid, dept, desig, cabin in faculty_specs:
            user = User.objects.filter(username=uname).first()
            if not user:
                user = User.objects.create_user(
                    username=uname, email=email, password=demo_password,
                    role='teacher', first_name=fn, last_name=ln,
                )
                TeacherProfile.objects.create(
                    user=user, faculty_id=fid, department=dept,
                    designation=desig, office_room=cabin, reputation_points=120,
                    bio=f"{desig} specializing in core undergraduate and postgraduate coursework."
                )
            teachers.append(user)

        # 3. Students
        student_specs = [
            ('aarav.sharma', 'aarav.sharma@student.gyaansetu.ac.in', 'Aarav', 'Sharma', 'EN2024CS014', 'Computer Science & Engineering', 4, 86),
            ('diya.patel', 'diya.patel@student.gyaansetu.ac.in', 'Diya', 'Patel', 'EN2024CS027', 'Computer Science & Engineering', 4, 114),
            ('rohan.verma', 'rohan.verma@student.gyaansetu.ac.in', 'Rohan', 'Verma', 'EN2024CS042', 'Computer Science & Engineering', 5, 58),
            ('ishita.sen', 'ishita.sen@student.gyaansetu.ac.in', 'Ishita', 'Sen', 'EN2024EC019', 'Electronics & Communication', 3, 72),
        ]
        students = []
        for uname, email, fn, ln, enr, dept, sem, rep in student_specs:
            user = User.objects.filter(username=uname).first()
            if not user:
                user = User.objects.create_user(
                    username=uname, email=email, password=demo_password,
                    role='student', first_name=fn, last_name=ln,
                )
                StudentProfile.objects.create(
                    user=user, enrollment_number=enr, department=dept,
                    semester=sem, academic_year='2024-2028', reputation_points=rep,
                    bio="Undergraduate scholar exploring systems, algorithms, and applied computing."
                )
            students.append(user)

        # 4. Subjects
        subject_specs = [
            ('CS301', 'Data Structures & Algorithms', 'Computer Science & Engineering', 3, 'Asymptotic analysis, trees, balanced BSTs, graphs, dynamic programming.', [teachers[0]]),
            ('CS401', 'Database Management Systems', 'Computer Science & Engineering', 4, 'Relational algebra, SQL, BCNF normalization, B+ trees, concurrency control.', [teachers[1]]),
            ('CS402', 'Operating Systems', 'Computer Science & Engineering', 4, 'Process scheduling, deadlocks, virtual memory, paging, file systems.', [teachers[0], teachers[1]]),
            ('EC301', 'Signals & Systems', 'Electronics & Communication', 3, 'LTI systems, Fourier transforms, Laplace analysis, Z-transforms.', [teachers[2]]),
            ('MA201', 'Discrete Mathematics & Graph Theory', 'Mathematics & Computing', 3, 'Logic, combinatorics, recurrence relations, planar graphs, trees.', [teachers[0]]),
        ]
        subjects = []
        for code, name, dept, sem, desc, t_list in subject_specs:
            sub, created = Subject.objects.get_or_create(
                subject_code=code,
                defaults={'name': name, 'department': dept, 'semester': sem, 'description': desc}
            )
            if created:
                sub.assigned_teachers.set(t_list)
            subjects.append(sub)

        # Follow subjects
        for st in students:
            SubjectFollow.objects.get_or_create(user=st, subject=subjects[0])
            SubjectFollow.objects.get_or_create(user=st, subject=subjects[1])

        # 5. Questions, Answers & Comments
        if Question.objects.count() == 0:
            q1 = Question.objects.create(
                title="Why does B+ Tree outperform standard Binary Search Trees for database disk indexing?",
                description="In CS401 we learned that B+ Trees keep keys only in internal nodes and store data pointers in leaf nodes. Why does high fanout matter so much for disk I/O compared to AVL or Red-Black trees?",
                code_snippet="// Fanout comparison\n// AVL: 2 children per node -> O(log2 N) disk seeks\n// B+ Tree (m=200): O(log200 N) disk seeks (~3-4 I/Os for millions of rows)",
                author=students[0],
                subject=subjects[1],
                tags="b-plus-tree, indexing, dbms",
                views=148,
                status='resolved',
                is_pinned=True,
                upvotes_count=12,
            )
            a1 = Answer.objects.create(
                question=q1,
                author=teachers[1],
                body="A single disk block (typically 4 KB to 16 KB) can store hundreds of keys and child pointers. By maximizing node fanout, a B+ Tree keeps tree height around **3 to 4 levels** even for tens of millions of records.\n\nAdditionally, linking all leaf nodes sequentially enables fast range scans (`WHERE id BETWEEN 100 AND 500`) without backtracking up the tree.",
                is_faculty_verified=True,
                verified_by=teachers[1],
                verification_note="Core indexing concept for Unit 4 exam.",
                verified_at=timezone.now(),
                is_accepted=True,
                upvotes_count=19,
            )
            Comment.objects.create(
                answer=a1,
                author=students[0],
                body="Thank you Professor! The linked leaf explanation makes range queries crystal clear."
            )

            q2 = Question.objects.create(
                title="How do we prove Dijkstra's Greedy Choice fails with negative edge weights?",
                description="I understand Bellman-Ford handles negative edges, but can someone show a minimal counterexample where Dijkstra produces a suboptimal path?",
                author=students[1],
                subject=subjects[0],
                tags="graphs, dijkstra, shortest-path",
                views=94,
                status='resolved',
                upvotes_count=8,
            )
            a2_peer = Answer.objects.create(
                question=q2,
                author=students[0],
                body="Consider 3 vertices: `A -> B` (weight 5), `A -> C` (weight 6), and `C -> B` (weight -3). Dijkstra pops `B` first with distance 5 and marks it finalized, missing the `A -> C -> B` path of total cost `6 + (-3) = 3`.",
                is_faculty_verified=True,
                verified_by=teachers[0],
                verification_note="Minimal, exact counterexample. Well explained.",
                verified_at=timezone.now(),
                is_accepted=True,
                upvotes_count=11,
            )

            q3 = Question.objects.create(
                title="Difference between Thrashing and High Page Fault Rate in Virtual Memory?",
                description="At what point does normal demand paging become thrashing, and how does the Working Set Model prevent it?",
                author=students[2],
                subject=subjects[2],
                tags="virtual-memory, paging, working-set",
                views=42,
                status='open',
                upvotes_count=5,
            )

            q4 = Question.objects.create(
                title="Region of Convergence (ROC) conditions for causal LTI systems in Z-Transform",
                description="How do we determine whether a rational Z-transform corresponds to a causal and stable system simultaneously?",
                author=students[3],
                subject=subjects[3],
                tags="z-transform, lti, roc",
                views=31,
                status='open',
                upvotes_count=4,
            )

            # Sample Bookmarks & Achievements
            Bookmark.objects.get_or_create(user=students[0], target_type='question', target_id=str(q1.id))
            UserAchievement.objects.get_or_create(user=students[0], achievement=ach_map['first_question'])
            UserAchievement.objects.get_or_create(user=students[0], achievement=ach_map['faculty_verified_contributor'])
            UserAchievement.objects.get_or_create(user=students[1], achievement=ach_map['academic_champion'])

        # 6. Verified PDF Study Materials
        if NoteResource.objects.count() == 0:
            pdf1_bytes = build_sample_pdf(
                "CS401: Database Normalization & BCNF",
                "Dr. Rajesh Kulkarni | Department of Computer Science & Engineering",
                [
                    "1. Functional Dependencies (FD): X -> Y means X uniquely determines Y.",
                    "2. First Normal Form (1NF): Atomic attribute values, no repeating groups.",
                    "3. Second Normal Form (2NF): No partial dependency on candidate key.",
                    "4. Third Normal Form (3NF): No transitive dependency of non-prime attrs.",
                    "5. Boyce-Codd Normal Form (BCNF): For every non-trivial FD X -> Y, X is a superkey.",
                    "6. Lossless Join & Dependency Preservation should be checked during decomposition.",
                ]
            )
            r1 = NoteResource(
                title="Unit 2: Complete Normalization & BCNF Lecture Notes",
                description="Official faculty lecture notes covering 1NF through BCNF decomposition with worked examples.",
                uploaded_by=teachers[1],
                subject=subjects[1],
                semester=4,
                unit="Unit 2",
                resource_type="lecture_note",
                tags="normalization, bcnf, dbms",
                is_official=True,
                verification_status="approved",
                verified_by=teachers[1],
                verification_note="Official semester 4 course handout.",
                verified_at=timezone.now(),
                download_count=84,
                upvotes_count=15,
            )
            r1.file.save("cs401_bcnf_notes.pdf", ContentFile(pdf1_bytes), save=False)
            r1.file_name = "cs401_bcnf_notes.pdf"
            r1.file_size_bytes = len(pdf1_bytes)
            r1.save()

            pdf2_bytes = build_sample_pdf(
                "CS301: AVL Trees & Graph Traversals",
                "Prof. Ananya Roy | Department of Computer Science & Engineering",
                [
                    "1. Balance Factor(v) = height(left) - height(right) in {-1, 0, +1}.",
                    "2. Four Rotation Cases: LL (Right), RR (Left), LR (Left-Right), RL (Right-Left).",
                    "3. BFS uses a FIFO queue and finds shortest paths in unweighted graphs.",
                    "4. DFS uses recursion/stack and enables topological sorting on DAGs.",
                ]
            )
            r2 = NoteResource(
                title="Unit 3: Balanced Search Trees & Graph Algorithms",
                description="Comprehensive peer notes verified by Prof. Ananya Roy for mid-semester preparation.",
                uploaded_by=students[1],
                subject=subjects[0],
                semester=3,
                unit="Unit 3",
                resource_type="lecture_note",
                tags="avl, bfs, dfs",
                is_official=False,
                verification_status="approved",
                verified_by=teachers[0],
                verification_note="Verified for accuracy and clarity.",
                verified_at=timezone.now(),
                download_count=62,
                upvotes_count=11,
            )
            r2.file.save("cs301_trees_graphs.pdf", ContentFile(pdf2_bytes), save=False)
            r2.file_name = "cs301_trees_graphs.pdf"
            r2.file_size_bytes = len(pdf2_bytes)
            r2.save()

            pdf3_bytes = build_sample_pdf(
                "CS402: Deadlocks & Banker's Algorithm",
                "Submitted by Rohan Verma | Pending Faculty Review",
                [
                    "Four Coffman Conditions: Mutual Exclusion, Hold & Wait, No Preemption, Circular Wait.",
                    "Banker's Algorithm checks Safe Sequence before granting resource allocation.",
                ]
            )
            r3 = NoteResource(
                title="Unit 4: Deadlock Avoidance Problem Set",
                description="Student-contributed solved examples awaiting faculty review.",
                uploaded_by=students[2],
                subject=subjects[2],
                semester=4,
                unit="Unit 4",
                resource_type="assignment",
                tags="deadlock, banker",
                is_official=False,
                verification_status="pending",
                download_count=0,
            )
            r3.file.save("cs402_deadlock_notes.pdf", ContentFile(pdf3_bytes), save=False)
            r3.file_name = "cs402_deadlock_notes.pdf"
            r3.file_size_bytes = len(pdf3_bytes)
            r3.save()

        # 7. Announcements & Notifications
        if Announcement.objects.count() == 0:
            Announcement.objects.create(
                title="Mid-Semester Study Material Drive",
                content="Students are encouraged to submit unit-wise lecture notes. Faculty coordinators will review and verify submissions within 24 hours.",
                author=teachers[0],
                department="All Departments",
                is_pinned=True,
                is_active=True,
            )
            Notification.send_notification(
                recipient=students[0],
                sender=teachers[1],
                notification_type='teacher_answered',
                title="Prof. Rajesh Kulkarni answered your question",
                message="Your DBMS question on B+ Tree indexing received a Faculty Verified explanation.",
                link="/academics/questions/",
            )
            ActivityLog.objects.create(
                user=teachers[0],
                action_type='Platform Seeded',
                description="Initialized GyaanSetu academic courses, faculty, students, Q&A, and PDF study materials."
            )

        self.stdout.write(self.style.SUCCESS("GyaanSetu demonstration data seeded successfully!"))
        self.stdout.write(f"Demo Faculty accounts: dr.ananya.roy, prof.rajesh.kulkarni, dr.meera.nair")
        self.stdout.write(f"Demo Student accounts: aarav.sharma, diya.patel, rohan.verma, ishita.sen")
        self.stdout.write(f"Demo password assigned for this seed run: {demo_password}")
