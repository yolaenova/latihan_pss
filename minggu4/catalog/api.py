from typing import Optional
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from ninja import NinjaAPI, Schema
from ninja.errors import HttpError

from catalog.models import Course, Enrollment, Lesson
from users.models import User

api = NinjaAPI(title="Simple LMS API", version="1.0")


@api.get("/hello")
def hello(request):
    return {"message": "Selamat datang di Simple LMS API"}


class CourseOut(Schema):
    id: int
    code: str
    title: str
    is_active: bool
    lecturer_username: str


class CourseIn(Schema):
    code: str
    title: str
    lecturer_id: int
    description: str = ""


class CourseUpdate(Schema):
    code: str
    title: str
    lecturer_id: int
    description: str
    is_active: bool


class CoursePatch(Schema):
    code: Optional[str] = None
    title: Optional[str] = None
    lecturer_id: Optional[int] = None
    description: Optional[str] = None
    is_active: Optional[bool] = None


def to_course_out(course):
    return {
        "id": course.id,
        "code": course.code,
        "title": course.title,
        "is_active": course.is_active,
        "lecturer_username": course.lecturer.username,
    }


@api.get("/courses", response=list[CourseOut])
def list_courses(request, limit: int = 20):
    limit = max(1, min(limit, 100))
    courses = Course.objects.select_related("lecturer").order_by("code")[:limit]
    return [to_course_out(course) for course in courses]


@api.get("/courses/{course_id}", response=CourseOut)
def detail_course(request, course_id: int):
    course = get_object_or_404(
        Course.objects.select_related("lecturer"), pk=course_id
    )
    return to_course_out(course)


@api.get("/courses/{course_id}/lessons")
def course_lessons(request, course_id: int):
    course = get_object_or_404(
        Course.objects.prefetch_related("lessons"), pk=course_id
    )
    return {
        "course_code": course.code,
        "lessons": [
            {"id": lesson.id, "title": lesson.title, "order": lesson.order}
            for lesson in course.lessons.all()
        ],
    }


@api.post("/courses", response={201: CourseOut})
def create_course(request, payload: CourseIn):
    if not payload.code.strip() or not payload.title.strip():
        raise HttpError(400, "Kode dan judul wajib diisi")

    lecturer = User.objects.filter(
        id=payload.lecturer_id, role="LECTURER"
    ).first()
    if lecturer is None:
        raise HttpError(400, "Lecturer tidak ditemukan")

    try:
        with transaction.atomic():
            course = Course.objects.create(
                code=payload.code.strip(),
                title=payload.title.strip(),
                description=payload.description,
                lecturer=lecturer,
            )
    except IntegrityError:
        raise HttpError(400, "Kode Course sudah digunakan")

    return 201, to_course_out(course)


@api.put("/courses/{course_id}", response=CourseOut)
def update_course(request, course_id: int, payload: CourseUpdate):
    course = get_object_or_404(Course, pk=course_id)
    if not payload.code.strip() or not payload.title.strip():
        raise HttpError(400, "Kode dan judul wajib diisi")

    lecturer = User.objects.filter(
        id=payload.lecturer_id, role="LECTURER"
    ).first()
    if lecturer is None:
        raise HttpError(400, "Lecturer tidak ditemukan")

    course.code = payload.code.strip()
    course.title = payload.title.strip()
    course.description = payload.description
    course.lecturer = lecturer
    course.is_active = payload.is_active

    try:
        with transaction.atomic():
            course.save()
    except IntegrityError:
        raise HttpError(400, "Kode Course sudah digunakan")

    return to_course_out(course)


@api.patch("/courses/{course_id}", response=CourseOut)
def patch_course(request, course_id: int, payload: CoursePatch):
    course = get_object_or_404(Course, pk=course_id)
    data = payload.dict(exclude_unset=True)

    if not data:
        raise HttpError(400, "Tidak ada data yang diperbarui")

    if "code" in data:
        if not data["code"].strip():
            raise HttpError(400, "Kode tidak boleh kosong")
        course.code = data["code"].strip()

    if "title" in data:
        if not data["title"].strip():
            raise HttpError(400, "Judul tidak boleh kosong")
        course.title = data["title"].strip()

    if "description" in data:
        course.description = data["description"]

    if "is_active" in data:
        course.is_active = data["is_active"]

    if "lecturer_id" in data:
        lecturer = User.objects.filter(
            id=data["lecturer_id"], role="LECTURER"
        ).first()
        if lecturer is None:
            raise HttpError(400, "Lecturer tidak ditemukan")
        course.lecturer = lecturer

    try:
        with transaction.atomic():
            course.save()
    except IntegrityError:
        raise HttpError(400, "Kode Course sudah digunakan")

    return to_course_out(course)


@api.delete("/courses/{course_id}", response={204: None})
def delete_course(request, course_id: int):
    course = get_object_or_404(Course, pk=course_id)
    course.delete()
    return 204, None


class LessonOut(Schema):
    id: int
    course_id: int
    course_code: str
    title: str
    content: str
    order: int


class LessonIn(Schema):
    course_id: int
    title: str
    content: str = ""
    order: int


class LessonUpdate(Schema):
    course_id: int
    title: str
    content: str
    order: int


class LessonPatch(Schema):
    course_id: Optional[int] = None
    title: Optional[str] = None
    content: Optional[str] = None
    order: Optional[int] = None


def to_lesson_out(lesson):
    return {
        "id": lesson.id,
        "course_id": lesson.course.id,
        "course_code": lesson.course.code,
        "title": lesson.title,
        "content": getattr(lesson, "content", ""),
        "order": lesson.order,
    }


@api.get("/lessons", response=list[LessonOut])
def list_lessons(request, limit: int = 20):
    limit = max(1, min(limit, 100))
    lessons = Lesson.objects.select_related("course").order_by(
        "course__code", "order"
    )[:limit]
    return [to_lesson_out(lesson) for lesson in lessons]


@api.get("/lessons/{lesson_id}", response=LessonOut)
def detail_lesson(request, lesson_id: int):
    lesson = get_object_or_404(
        Lesson.objects.select_related("course"), pk=lesson_id
    )
    return to_lesson_out(lesson)


@api.post("/lessons", response={201: LessonOut})
def create_lesson(request, payload: LessonIn):
    if not payload.title.strip():
        raise HttpError(400, "Judul lesson wajib diisi")

    course = Course.objects.filter(id=payload.course_id).first()
    if course is None:
        raise HttpError(404, "Course tidak ditemukan")

    if Lesson.objects.filter(course=course, order=payload.order).exists():
        raise HttpError(400, "Nomor urut (order) sudah digunakan pada Course ini")

    try:
        with transaction.atomic():
            lesson = Lesson.objects.create(
                course=course,
                title=payload.title.strip(),
                content=payload.content,
                order=payload.order,
            )
    except IntegrityError:
        raise HttpError(400, "Nomor urut (order) sudah digunakan pada Course ini")

    return 201, to_lesson_out(lesson)


@api.put("/lessons/{lesson_id}", response=LessonOut)
def update_lesson(request, lesson_id: int, payload: LessonUpdate):
    lesson = get_object_or_404(Lesson.objects.select_related("course"), pk=lesson_id)
    if not payload.title.strip():
        raise HttpError(400, "Judul lesson wajib diisi")

    course = Course.objects.filter(id=payload.course_id).first()
    if course is None:
        raise HttpError(404, "Course tidak ditemukan")

    if (
        Lesson.objects.filter(course=course, order=payload.order)
        .exclude(id=lesson.id)
        .exists()
    ):
        raise HttpError(400, "Nomor urut (order) sudah digunakan pada Course ini")

    lesson.course = course
    lesson.title = payload.title.strip()
    lesson.content = payload.content
    lesson.order = payload.order

    try:
        with transaction.atomic():
            lesson.save()
    except IntegrityError:
        raise HttpError(400, "Nomor urut (order) sudah digunakan pada Course ini")

    return to_lesson_out(lesson)


@api.patch("/lessons/{lesson_id}", response=LessonOut)
def patch_lesson(request, lesson_id: int, payload: LessonPatch):
    lesson = get_object_or_404(Lesson.objects.select_related("course"), pk=lesson_id)
    data = payload.dict(exclude_unset=True)

    if not data:
        raise HttpError(400, "Tidak ada data yang diperbarui")

    target_course = lesson.course
    if "course_id" in data:
        target_course = Course.objects.filter(id=data["course_id"]).first()
        if target_course is None:
            raise HttpError(404, "Course tidak ditemukan")

    target_order = data.get("order", lesson.order)
    if (
        Lesson.objects.filter(course=target_course, order=target_order)
        .exclude(id=lesson.id)
        .exists()
    ):
        raise HttpError(400, "Nomor urut (order) sudah digunakan pada Course ini")

    if "title" in data:
        if not data["title"].strip():
            raise HttpError(400, "Judul tidak boleh kosong")
        lesson.title = data["title"].strip()

    if "content" in data:
        lesson.content = data["content"]

    lesson.course = target_course
    lesson.order = target_order

    try:
        with transaction.atomic():
            lesson.save()
    except IntegrityError:
        raise HttpError(400, "Nomor urut (order) sudah digunakan pada Course ini")

    return to_lesson_out(lesson)


@api.delete("/lessons/{lesson_id}", response={204: None})
def delete_lesson(request, lesson_id: int):
    lesson = get_object_or_404(Lesson, pk=lesson_id)
    lesson.delete()
    return 204, None


class EnrollmentOut(Schema):
    id: int
    student_id: int
    student_username: str
    course_id: int
    course_code: str
    course_title: str


class EnrollmentIn(Schema):
    student_id: int
    course_id: int


def to_enrollment_out(enrollment):
    return {
        "id": enrollment.id,
        "student_id": enrollment.student.id,
        "student_username": enrollment.student.username,
        "course_id": enrollment.course.id,
        "course_code": enrollment.course.code,
        "course_title": enrollment.course.title,
    }


@api.get("/enrollments", response=list[EnrollmentOut])
def list_enrollments(request, limit: int = 20):
    limit = max(1, min(limit, 100))
    enrollments = Enrollment.objects.select_related("student", "course").order_by(
        "-id"
    )[:limit]
    return [to_enrollment_out(item) for item in enrollments]


@api.post("/enrollments", response={201: EnrollmentOut})
def create_enrollment(request, payload: EnrollmentIn):
    student = User.objects.filter(
        id=payload.student_id, role="STUDENT"
    ).first()
    if student is None:
        raise HttpError(400, "Mahasiswa (role STUDENT) tidak ditemukan")

    course = Course.objects.filter(id=payload.course_id).first()
    if course is None:
        raise HttpError(404, "Course tidak ditemukan")

    if Enrollment.objects.filter(student=student, course=course).exists():
        raise HttpError(400, "Mahasiswa sudah terdaftar pada Course ini")

    try:
        with transaction.atomic():
            enrollment = Enrollment.objects.create(
                student=student,
                course=course,
            )
    except IntegrityError:
        raise HttpError(400, "Mahasiswa sudah terdaftar pada Course ini")

    return 201, to_enrollment_out(enrollment)


@api.delete("/enrollments/{enrollment_id}", response={204: None})
def delete_enrollment(request, enrollment_id: int):
    enrollment = get_object_or_404(Enrollment, pk=enrollment_id)
    enrollment.delete()
    return 204, None