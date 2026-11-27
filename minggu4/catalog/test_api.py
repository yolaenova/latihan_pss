from django.test import TestCase
from users.models import User
from catalog.models import Course, Lesson, Enrollment


class CourseAPITest(TestCase):
    def setUp(self):
        self.lecturer = User.objects.create_user(
            username="api_lecturer", password="test12345", role="LECTURER"
        )
        self.course = Course.objects.create(
            code="API_TEST", title="Course API Test", lecturer=self.lecturer
        )

    def test_list_courses(self):
        response = self.client.get("/api/courses?limit=5")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(any(row["code"] == "API_TEST" for row in response.json()))

    def test_detail_course(self):
        response = self.client.get(f"/api/courses/{self.course.id}")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["code"], "API_TEST")

    def test_course_not_found(self):
        response = self.client.get("/api/courses/99999999")
        self.assertEqual(response.status_code, 404)

    def test_put_course(self):
        response = self.client.put(
            f"/api/courses/{self.course.id}",
            data={
                "code": "API_UPDATED",
                "title": "Course Diperbarui",
                "lecturer_id": self.lecturer.id,
                "description": "Update dengan PUT",
                "is_active": True,
            },
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        self.course.refresh_from_db()
        self.assertEqual(self.course.title, "Course Diperbarui")

    def test_patch_course(self):
        response = self.client.patch(
            f"/api/courses/{self.course.id}",
            data={"title": "Judul Baru"},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        self.course.refresh_from_db()
        self.assertEqual(self.course.title, "Judul Baru")
        self.assertEqual(self.course.code, "API_TEST")

    def test_delete_course(self):
        response = self.client.delete(f"/api/courses/{self.course.id}")
        self.assertEqual(response.status_code, 204)
        self.assertFalse(Course.objects.filter(id=self.course.id).exists())


class LessonAndEnrollmentAPITest(TestCase):
    def setUp(self):
        self.lecturer = User.objects.create_user(
            username="dosen_api", password="test12345", role="LECTURER"
        )
        self.student = User.objects.create_user(
            username="mhs_api", password="test12345", role="STUDENT"
        )
        self.course = Course.objects.create(
            code="LMS101", title="Dasar Pemrograman Web", lecturer=self.lecturer
        )
        self.lesson = Lesson.objects.create(
            course=self.course,
            title="Pertemuan 1: Pengenalan",
            content="Materi pengenalan",
            order=1,
        )

    def test_create_lesson_success(self):
        response = self.client.post(
            "/api/lessons",
            data={
                "course_id": self.course.id,
                "title": "Pertemuan 2: HTTP & REST",
                "content": "Materi REST API",
                "order": 2,
            },
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["title"], "Pertemuan 2: HTTP & REST")
        self.assertEqual(response.json()["order"], 2)

    def test_update_lesson_put_and_patch(self):
        res_put = self.client.put(
            f"/api/lessons/{self.lesson.id}",
            data={
                "course_id": self.course.id,
                "title": "Pertemuan 1: Update PUT",
                "content": "Konten diperbarui",
                "order": 1,
            },
            content_type="application/json",
        )
        self.assertEqual(res_put.status_code, 200)
        self.lesson.refresh_from_db()
        self.assertEqual(self.lesson.title, "Pertemuan 1: Update PUT")

        res_patch = self.client.patch(
            f"/api/lessons/{self.lesson.id}",
            data={"title": "Pertemuan 1: Update PATCH"},
            content_type="application/json",
        )
        self.assertEqual(res_patch.status_code, 200)
        self.lesson.refresh_from_db()
        self.assertEqual(self.lesson.title, "Pertemuan 1: Update PATCH")

    def test_delete_lesson_success(self):
        response = self.client.delete(f"/api/lessons/{self.lesson.id}")
        self.assertEqual(response.status_code, 204)
        self.assertFalse(Lesson.objects.filter(id=self.lesson.id).exists())

    def test_create_lesson_course_not_found(self):
        response = self.client.post(
            "/api/lessons",
            data={
                "course_id": 99999999,
                "title": "Materi Course Gaib",
                "content": "Tidak akan tersimpan",
                "order": 1,
            },
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 404)

    def test_create_enrollment_success(self):
        response = self.client.post(
            "/api/enrollments",
            data={
                "student_id": self.student.id,
                "course_id": self.course.id,
            },
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["student_username"], "mhs_api")
        self.assertEqual(response.json()["course_code"], "LMS101")

    def test_create_enrollment_duplicate_fails(self):
        Enrollment.objects.create(student=self.student, course=self.course)
        response = self.client.post(
            "/api/enrollments",
            data={
                "student_id": self.student.id,
                "course_id": self.course.id,
            },
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)