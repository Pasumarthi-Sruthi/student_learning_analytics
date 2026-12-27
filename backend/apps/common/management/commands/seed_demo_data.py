from datetime import timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.analytics.recommender import sync_recommendations_for_attempt
from apps.assessments.grading import grade_and_finalize_attempt
from apps.assessments.models import (
    Assessment,
    AssessmentAnswer,
    AssessmentAttempt,
    AssessmentRequest,
    Difficulty,
    Question,
)
from apps.courses.models import Course, Enrollment, LearningMaterial, Topic


class Command(BaseCommand):
    help = "Seeds realistic demonstration data for all 3 roles (idempotent)."

    @transaction.atomic
    def handle(self, *args, **options):
        self.stdout.write("Seeding demonstration data...")

        # 1. Users (demo accounts)
        admin, _ = User.objects.get_or_create(
            email="admin@learnai.edu",
            defaults={
                "full_name": "Ananya Sharma",
                "role": User.Role.ADMIN,
                "department": "Administration",
                "is_staff": True,
                "is_superuser": True,
            },
        )
        admin.set_password("Admin@12345")
        admin.save()

        inst1, _ = User.objects.get_or_create(
            email="instructor@learnai.edu",
            defaults={
                "full_name": "Dr. Vikram Rao",
                "role": User.Role.INSTRUCTOR,
                "department": "Computer Science",
            },
        )
        inst1.set_password("Instructor@12345")
        inst1.save()

        inst2, _ = User.objects.get_or_create(
            email="priya.instructor@learnai.edu",
            defaults={
                "full_name": "Prof. Priya Menon",
                "role": User.Role.INSTRUCTOR,
                "department": "Data Science",
            },
        )
        inst2.set_password("Instructor@12345")
        inst2.save()

        student_specs = [
            ("student@learnai.edu", "Rohan Kulkarni", "CS2026-001", "Computer Science"),
            ("meera@learnai.edu", "Meera Nair", "CS2026-002", "Computer Science"),
            ("arjun@learnai.edu", "Arjun Verma", "CS2026-003", "Data Science"),
            ("sneha@learnai.edu", "Sneha Patel", "CS2026-004", "Computer Science"),
        ]
        students = []
        for email, name, roll, dept in student_specs:
            st, _ = User.objects.get_or_create(
                email=email,
                defaults={
                    "full_name": name,
                    "role": User.Role.STUDENT,
                    "roll_number": roll,
                    "department": dept,
                },
            )
            st.set_password("Student@12345")
            st.save()
            students.append(st)

        s_rohan, s_meera, s_arjun, s_sneha = students

        # 2. Courses
        dbms, _ = Course.objects.get_or_create(
            code="CS301",
            defaults={
                "title": "Database Management Systems",
                "description": "Relational modeling, SQL optimization, normalization, ACID transactions, and indexing.",
                "instructor": inst1,
            },
        )
        dsa, _ = Course.objects.get_or_create(
            code="CS204",
            defaults={
                "title": "Data Structures & Algorithms",
                "description": "Trees, graphs, dynamic programming, greedy methods, and asymptotic complexity.",
                "instructor": inst1,
            },
        )
        ml, _ = Course.objects.get_or_create(
            code="DS401",
            defaults={
                "title": "Applied Machine Learning",
                "description": "Supervised learning, model evaluation, regularization, and feature engineering.",
                "instructor": inst2,
            },
        )

        # 3. Enrollments (Notice: s_rohan is NOT enrolled in DS401 to demonstrate enrollment isolation!)
        for st in [s_rohan, s_meera, s_sneha]:
            Enrollment.objects.get_or_create(student=st, course=dbms, defaults={"status": "ACTIVE"})
        for st in [s_rohan, s_meera, s_arjun]:
            Enrollment.objects.get_or_create(student=st, course=dsa, defaults={"status": "ACTIVE"})
        for st in [s_meera, s_arjun, s_sneha]:
            Enrollment.objects.get_or_create(student=st, course=ml, defaults={"status": "ACTIVE"})

        # 4. Topics
        t_norm, _ = Topic.objects.get_or_create(
            course=dbms,
            name="Normalization & Normal Forms",
            defaults={"description": "1NF, 2NF, 3NF, BCNF, functional dependencies, and lossless decomposition.", "order_index": 1},
        )
        t_txn, _ = Topic.objects.get_or_create(
            course=dbms,
            name="Transactions & Concurrency",
            defaults={"description": "ACID properties, serializability, locks, deadlocks, and isolation levels.", "order_index": 2},
        )
        t_idx, _ = Topic.objects.get_or_create(
            course=dbms,
            name="Indexing & Query Plans",
            defaults={"description": "B+ trees, hash indexes, composite keys, and query execution optimization.", "order_index": 3},
        )
        t_trees, _ = Topic.objects.get_or_create(
            course=dsa,
            name="Trees & Binary Search Trees",
            defaults={"description": "Traversals, BST invariants, AVL rotations, and heap structures.", "order_index": 1},
        )
        t_graphs, _ = Topic.objects.get_or_create(
            course=dsa,
            name="Graph Algorithms",
            defaults={"description": "BFS, DFS, Dijkstra shortest path, topological sort, and MST.", "order_index": 2},
        )
        t_eval, _ = Topic.objects.get_or_create(
            course=ml,
            name="Model Evaluation & Metrics",
            defaults={"description": "Precision, recall, F1, ROC-AUC, cross-validation, and bias-variance trade-off.", "order_index": 1},
        )

        # 5. Learning Materials (with extracted text for AI grounding + recommendations)
        LearningMaterial.objects.get_or_create(
            course=dbms,
            topic=t_norm,
            title="Normalization Cheat Sheet (1NF to BCNF)",
            defaults={
                "uploaded_by": inst1,
                "material_type": LearningMaterial.MaterialType.LINK,
                "external_url": "https://www.postgresql.org/docs/current/ddl.html",
                "description": "Concise walkthrough of functional dependencies, partial/transitive dependencies, and BCNF decomposition.",
                "extracted_text": (
                    "First Normal Form (1NF) requires atomic column values with no repeating groups. "
                    "Second Normal Form (2NF) removes partial dependencies on composite primary keys. "
                    "Third Normal Form (3NF) eliminates transitive dependencies between non-key attributes. "
                    "Boyce-Codd Normal Form (BCNF) strengthens 3NF by requiring every determinant to be a superkey."
                ),
            },
        )
        LearningMaterial.objects.get_or_create(
            course=dbms,
            topic=t_txn,
            title="PostgreSQL MVCC & ACID Transactions Guide",
            defaults={
                "uploaded_by": inst1,
                "material_type": LearningMaterial.MaterialType.LINK,
                "external_url": "https://www.postgresql.org/docs/current/mvcc.html",
                "description": "Explains Atomicity, Consistency, Isolation, Durability, SELECT FOR UPDATE, and lock contention.",
                "extracted_text": (
                    "ACID guarantees reliable database transactions. Atomicity ensures all-or-nothing execution. "
                    "Isolation levels include Read Committed, Repeatable Read, and Serializable. "
                    "PostgreSQL uses Multi-Version Concurrency Control (MVCC) and row-level locking via SELECT FOR UPDATE."
                ),
            },
        )
        LearningMaterial.objects.get_or_create(
            course=dsa,
            topic=t_graphs,
            title="Shortest Path & Graph Traversal Notes",
            defaults={
                "uploaded_by": inst1,
                "material_type": LearningMaterial.MaterialType.LINK,
                "external_url": "https://cp-algorithms.com/graph/breadth-first-search.html",
                "description": "BFS vs DFS trade-offs, Dijkstra complexity with binary heaps, and negative edge limitations.",
                "extracted_text": (
                    "BFS finds shortest paths in unweighted graphs using a FIFO queue in O(V + E) time. "
                    "DFS uses a stack or recursion for cycle detection and topological sorting. "
                    "Dijkstra finds single-source shortest paths for non-negative edge weights in O((V + E) log V)."
                ),
            },
        )
        LearningMaterial.objects.get_or_create(
            course=ml,
            topic=t_eval,
            title="Classification Metrics & Cross-Validation Guide",
            defaults={
                "uploaded_by": inst2,
                "material_type": LearningMaterial.MaterialType.LINK,
                "external_url": "https://scikit-learn.org/stable/modules/model_evaluation.html",
                "description": "Choosing between accuracy, precision, recall, F1 score, and stratified K-fold validation.",
                "extracted_text": (
                    "Precision measures TP/(TP+FP) while Recall measures TP/(TP+FN). "
                    "F1 score is the harmonic mean of precision and recall, ideal for imbalanced datasets. "
                    "Stratified K-fold cross-validation preserves class ratios across folds."
                ),
            },
        )

        # 6. Helper to create approved assessments + questions idempotently
        now = timezone.now()

        def ensure_assessment(title, course, topic, difficulty, duration, release_mode, results_released, status, q_specs):
            asm, created = Assessment.objects.get_or_create(
                title=title,
                course=course,
                defaults={
                    "topic": topic,
                    "created_by": course.instructor,
                    "description": f"Curated {difficulty.lower()} assessment covering {topic.name}.",
                    "difficulty": difficulty,
                    "duration_minutes": duration,
                    "passing_marks": Decimal(str(round(len(q_specs) * 0.5, 2))),
                    "status": status,
                    "release_mode": release_mode,
                    "results_released": results_released,
                    "published_at": now - timedelta(days=5) if status == Assessment.Status.PUBLISHED else None,
                },
            )
            if created:
                for q_topic, q_text, oa, ob, oc, od, correct, exp, q_src, q_status in q_specs:
                    Question.objects.create(
                        assessment=asm,
                        topic=q_topic,
                        question_text=q_text,
                        option_a=oa,
                        option_b=ob,
                        option_c=oc,
                        option_d=od,
                        correct_option=correct,
                        explanation=exp,
                        difficulty=difficulty,
                        marks=Decimal("1.00"),
                        source=q_src,
                        review_status=q_status,
                        reviewed_by=course.instructor if q_status != Question.ReviewStatus.DRAFT else None,
                        reviewed_at=now - timedelta(days=6) if q_status != Question.ReviewStatus.DRAFT else None,
                    )
                asm.recalculate_total_marks()
            return asm

        asm_dbms = ensure_assessment(
            title="DBMS Midterm: Normalization & ACID",
            course=dbms,
            topic=t_norm,
            difficulty=Difficulty.MEDIUM,
            duration=20,
            release_mode=Assessment.ReleaseMode.IMMEDIATE,
            results_released=True,
            status=Assessment.Status.PUBLISHED,
            q_specs=[
                (
                    t_norm,
                    "Which normal form specifically eliminates partial dependencies on a composite primary key?",
                    "1NF", "2NF", "3NF", "BCNF", "B",
                    "2NF removes partial dependencies where a non-prime attribute depends on part of a composite key.",
                    "AI", "APPROVED",
                ),
                (
                    t_norm,
                    "In BCNF, every non-trivial functional dependency X -> Y must satisfy which condition?",
                    "Y is a prime attribute", "X is a superkey", "X has at most one column", "Y contains only integers", "B",
                    "BCNF requires that every determinant X be a superkey of the relation.",
                    "AI", "APPROVED",
                ),
                (
                    t_norm,
                    "Which dependency is removed when moving a relation from 2NF to 3NF?",
                    "Multi-valued dependency", "Transitive dependency", "Atomic dependency", "Circular foreign key", "B",
                    "3NF eliminates transitive dependencies between non-prime attributes.",
                    "AI", "APPROVED",
                ),
                (
                    t_txn,
                    "Which SQL clause locks selected rows inside a transaction to prevent concurrent race conditions?",
                    "GROUP BY", "SELECT ... FOR UPDATE", "ORDER BY DESC", "DISTINCT ON", "B",
                    "SELECT ... FOR UPDATE acquires row-level exclusive locks until the transaction commits or rolls back.",
                    "MANUAL", "APPROVED",
                ),
                (
                    t_txn,
                    "Which ACID property guarantees that a transaction executes completely or has no effect at all?",
                    "Atomicity", "Consistency", "Isolation", "Durability", "A",
                    "Atomicity treats a transaction as an indivisible unit of work (all-or-nothing).",
                    "AI", "APPROVED",
                ),
                (
                    t_txn,
                    "What concurrency mechanism does PostgreSQL primarily use so readers do not block writers?",
                    "Table-wide write lock", "MVCC (Multi-Version Concurrency Control)", "Single-threaded execution", "Client-side localStorage", "B",
                    "PostgreSQL MVCC keeps snapshot versions so concurrent readers and writers rarely block each other.",
                    "AI", "APPROVED",
                ),
            ],
        )

        asm_dbms_idx = ensure_assessment(
            title="Indexing & Query Optimization Quiz",
            course=dbms,
            topic=t_idx,
            difficulty=Difficulty.EASY,
            duration=15,
            release_mode=Assessment.ReleaseMode.IMMEDIATE,
            results_released=True,
            status=Assessment.Status.PUBLISHED,
            q_specs=[
                (
                    t_idx,
                    "Which data structure is most commonly used as the default index type in PostgreSQL?",
                    "Linked List", "B-Tree", "FIFO Queue", "Min-Heap", "B",
                    "B-Tree handles equality and range queries efficiently in logarithmic time.",
                    "AI", "APPROVED",
                ),
                (
                    t_idx,
                    "What SQL command inspects the execution plan chosen by PostgreSQL without running the query?",
                    "DESCRIBE PLAN", "EXPLAIN", "SHOW INDEXES", "AUDIT QUERY", "B",
                    "EXPLAIN displays the planner's estimated execution plan; EXPLAIN ANALYZE executes it.",
                    "AI", "APPROVED",
                ),
                (
                    t_idx,
                    "What is a trade-off of adding too many indexes on a write-heavy table?",
                    "Faster INSERT performance", "Increased write overhead and storage usage", "Loss of ACID compliance", "Automatic removal of primary keys", "B",
                    "Every INSERT/UPDATE/DELETE must maintain all associated indexes.",
                    "AI", "APPROVED",
                ),
                (
                    t_idx,
                    "For a composite index on (course_id, status), which query can most effectively use it?",
                    "WHERE status = 'ACTIVE' only", "WHERE course_id = X AND status = 'ACTIVE'", "ORDER BY created_at", "SELECT COUNT(*) without WHERE", "B",
                    "Leftmost prefix rule allows queries filtering on course_id (and optionally status) to use the index.",
                    "MANUAL", "APPROVED",
                ),
            ],
        )

        asm_dsa_graphs = ensure_assessment(
            title="Graph Algorithms Mastery Check",
            course=dsa,
            topic=t_graphs,
            difficulty=Difficulty.MEDIUM,
            duration=18,
            release_mode=Assessment.ReleaseMode.MANUAL,  # Demonstrates hidden answers until instructor release!
            results_released=False,
            status=Assessment.Status.PUBLISHED,
            q_specs=[
                (
                    t_graphs,
                    "Which traversal finds the shortest path in an unweighted graph?",
                    "Depth-First Search", "Breadth-First Search", "Inorder Traversal", "Quickselect", "B",
                    "BFS explores nodes layer-by-layer, guaranteeing shortest path length in unweighted graphs.",
                    "AI", "APPROVED",
                ),
                (
                    t_graphs,
                    "Dijkstra's algorithm fails to guarantee optimality when a graph contains:",
                    "Disconnected components", "Negative edge weights", "More than 100 vertices", "Self-loops of weight 0", "B",
                    "Negative edge weights break Dijkstra's greedy relaxation invariant.",
                    "AI", "APPROVED",
                ),
                (
                    t_graphs,
                    "Which data structure is used to implement Breadth-First Search?",
                    "Stack", "FIFO Queue", "Disjoint Set Union", "Trie", "B",
                    "BFS dequeues the oldest discovered vertex first using a FIFO queue.",
                    "AI", "APPROVED",
                ),
                (
                    t_graphs,
                    "Topological sorting is only possible on which class of graphs?",
                    "Complete graphs", "Directed Acyclic Graphs (DAGs)", "Undirected trees with cycles", "Bipartite multigraphs", "B",
                    "Cycles make a linear dependency ordering impossible.",
                    "AI", "APPROVED",
                ),
            ],
        )

        asm_ml = ensure_assessment(
            title="Model Evaluation Foundations",
            course=ml,
            topic=t_eval,
            difficulty=Difficulty.MEDIUM,
            duration=15,
            release_mode=Assessment.ReleaseMode.IMMEDIATE,
            results_released=True,
            status=Assessment.Status.PUBLISHED,
            q_specs=[
                (
                    t_eval,
                    "Which metric is best suited for evaluating a classifier on a heavily imbalanced fraud dataset?",
                    "Raw Accuracy", "F1 Score / PR-AUC", "Mean Squared Error", "R-squared", "B",
                    "Accuracy can be misleading on imbalanced data; F1 balances precision and recall.",
                    "AI", "APPROVED",
                ),
                (
                    t_eval,
                    "What does Recall measure in binary classification?",
                    "TP / (TP + FP)", "TP / (TP + FN)", "TN / (TN + FP)", "(TP + TN) / Total", "B",
                    "Recall measures the fraction of actual positive cases correctly identified.",
                    "AI", "APPROVED",
                ),
                (
                    t_eval,
                    "High training accuracy combined with poor validation accuracy typically indicates:",
                    "Underfitting", "Overfitting (high variance)", "Zero bias and zero variance", "Insufficient feature scaling only", "B",
                    "The model memorized training noise instead of generalizing.",
                    "AI", "APPROVED",
                ),
                (
                    t_eval,
                    "Why is Stratified K-Fold preferred over standard K-Fold for imbalanced classification?",
                    "It runs without labels", "It preserves class proportions in each fold", "It eliminates test sets", "It doubles feature count", "B",
                    "Stratification ensures every fold reflects the overall target distribution.",
                    "AI", "APPROVED",
                ),
            ],
        )

        # 7. Pending AI Review Assessment (from a student request!) for live Instructor Review demo
        req_pending, req_created = AssessmentRequest.objects.get_or_create(
            student=s_rohan,
            course=dsa,
            topic=t_trees,
            defaults={
                "difficulty": Difficulty.EASY,
                "question_count": 4,
                "duration_minutes": 15,
                "notes": "Would love extra practice on BST traversals and AVL rotations before the quiz.",
                "status": AssessmentRequest.Status.PENDING_REVIEW,
            },
        )
        asm_pending = ensure_assessment(
            title="Trees & Binary Search Trees (Easy Test)",
            course=dsa,
            topic=t_trees,
            difficulty=Difficulty.EASY,
            duration=15,
            release_mode=Assessment.ReleaseMode.IMMEDIATE,
            results_released=False,
            status=Assessment.Status.PENDING_REVIEW,
            q_specs=[
                (
                    t_trees,
                    "Which traversal of a Binary Search Tree yields values in sorted ascending order?",
                    "Preorder", "Inorder", "Postorder", "Level-order", "B",
                    "Inorder traversal (Left, Root, Right) visits BST nodes in ascending order.",
                    "AI", "DRAFT",
                ),
                (
                    t_trees,
                    "What is the average-case lookup time complexity in a balanced Binary Search Tree?",
                    "O(1)", "O(log n)", "O(n)", "O(n log n)", "B",
                    "Each comparison halves the remaining subtree in a balanced BST.",
                    "AI", "DRAFT",
                ),
                (
                    t_trees,
                    "An AVL tree maintains balance by keeping every node's balance factor within:",
                    "-1, 0, or +1", "0 to +5", "-2 to +2", "Any prime number", "A",
                    "AVL trees perform single or double rotations whenever |height(L)-height(R)| > 1.",
                    "AI", "DRAFT",
                ),
                (
                    t_trees,
                    "Which property holds for every node in a Max-Heap?",
                    "Left child < Right child", "Parent >= both children", "All leaves have identical values", "Inorder traversal is sorted", "B",
                    "In a Max-Heap, every parent key is greater than or equal to its children.",
                    "AI", "DRAFT",
                ),
            ],
        )
        if req_created and not asm_pending.source_request_id:
            asm_pending.source_request = req_pending
            asm_pending.save(update_fields=["source_request"])

        # 8. Seed Completed Attempts with realistic score distributions (including <50% weak topics!)
        def seed_attempt(assessment, student, correct_map, days_ago):
            if AssessmentAttempt.objects.filter(assessment=assessment, student=student).exists():
                return
            qs = list(assessment.questions.filter(review_status="APPROVED").order_by("created_at"))
            started = now - timedelta(days=days_ago, minutes=assessment.duration_minutes)
            attempt = AssessmentAttempt.objects.create(
                assessment=assessment,
                student=student,
                status=AssessmentAttempt.Status.IN_PROGRESS,
                question_order=[str(q.id) for q in qs],
                started_at=started,
                expires_at=started + timedelta(minutes=assessment.duration_minutes),
            )
            for idx, q in enumerate(qs):
                should_be_correct = correct_map[idx] if idx < len(correct_map) else False
                chosen = q.correct_option if should_be_correct else ("A" if q.correct_option != "A" else "C")
                AssessmentAnswer.objects.create(attempt=attempt, question=q, selected_option=chosen)
            graded = grade_and_finalize_attempt(attempt.id)
            AssessmentAttempt.objects.filter(id=graded.id).update(submitted_at=started + timedelta(minutes=10))
            graded.refresh_from_db()
            sync_recommendations_for_attempt(graded)

        # Rohan: Weak in Normalization (1/3 = 33.3% -> HIGH/MEDIUM rec!), Strong in Transactions (3/3 = 100%)
        seed_attempt(asm_dbms, s_rohan, [False, True, False, True, True, True], days_ago=4)
        # Meera: Strong across both
        seed_attempt(asm_dbms, s_meera, [True, True, True, True, True, False], days_ago=3)
        # Sneha: Struggled overall (1/6 = 16.7% -> HIGH priority recs!)
        seed_attempt(asm_dbms, s_sneha, [False, False, False, True, False, False], days_ago=2)
        # Rohan submitted MANUAL-mode DSA Graph quiz (results hidden until instructor releases!)
        seed_attempt(asm_dsa_graphs, s_rohan, [True, False, True, True], days_ago=1)
        # ML attempts
        seed_attempt(asm_ml, s_meera, [True, True, True, True], days_ago=2)
        seed_attempt(asm_ml, s_arjun, [False, False, True, False], days_ago=1)

        self.stdout.write(self.style.SUCCESS("Seed complete!"))
        self.stdout.write("  Admin:      admin@learnai.edu / Admin@12345")
        self.stdout.write("  Instructor: instructor@learnai.edu / Instructor@12345")
        self.stdout.write("  Instructor: priya.instructor@learnai.edu / Instructor@12345")
        self.stdout.write("  Student:    student@learnai.edu / Student@12345")
