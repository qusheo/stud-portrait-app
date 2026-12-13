from django.http import JsonResponse
from django.views.decorators.http import require_GET

from portrait.models import Teacher, User as PortraitUser


@require_GET
def scientific_activity(request):
    try:
        teacher_id = int(request.GET.get('teacher_id', ''))
        if teacher_id < 1:
            raise ValueError()
    except (ValueError, TypeError):
        return JsonResponse({'ok': False, 'message': 'Invalid teacher_id'}, status=400)
    from portrait.endpoints.science import response
    return response(request, teacher_id=teacher_id)


def serialize_teacher(teacher):
    educations = [
        {
            'education_type': item.education_type,
            'direction': item.direction,
            'qualification': item.qualification,
        }
        for item in teacher.educations.all()
    ]
    first = educations[0] if educations else {}
    institution = teacher.institution.inst_name if teacher.institution_id else ''
    return {
        'id': teacher.id,
        'source_row': teacher.source_row,
        'name': teacher.name,
        'gender': teacher.gender or '',
        'position': teacher.position or '',
        'disciplines': [item.name for item in teacher.discipline_rows.all()],
        'institution': institution,
        'institution_id': teacher.institution_id,
        'edu_level': first.get('education_type', ''),
        'academic_degree': teacher.academic_degree or '',
        'academic_title': teacher.academic_title or '',
        'qualification': first.get('qualification', ''),
        'experience': teacher.experience,
        'education': educations,
        'education_details': [value for value in (first.get('education_type'), first.get('direction'), first.get('qualification')) if value] if first else [],
        'professional_development': teacher.professional_development or [],
        'professional_retraining': teacher.professional_retraining or [],
    }


@require_GET
def get_teachers_table(request):
    teachers = Teacher.objects.select_related('institution').prefetch_related('educations', 'discipline_rows').order_by('id')
    return JsonResponse({'ok': True, 'data': [serialize_teacher(teacher) for teacher in teachers]})


@require_GET
def get_teacher_by_id(request):
    try:
        teacher_id = int(request.GET.get('teacher_id', ''))
    except ValueError:
        return JsonResponse({'ok': False, 'message': 'teacher_id must be an integer'}, status=400)
    teacher = Teacher.objects.select_related('institution').prefetch_related('educations', 'discipline_rows').filter(pk=teacher_id).first()
    if teacher is None:
        return JsonResponse({'ok': False, 'message': 'Teacher not found'}, status=404)
    data = serialize_teacher(teacher)
    data.update(teacher_id=teacher.id, interests=[])
    return JsonResponse({'ok': True, 'data': data})

@require_GET
def get_my_teacher_profile(request):
    """Return the authenticated teacher's own profile."""
    if not request.user.is_authenticated:
        return JsonResponse(
            {"ok": False, "message": "Требуется авторизация"},
            status=401,
        )

    account = (
        PortraitUser.objects
        .select_related("teacher__institution")
        .prefetch_related(
            "teacher__educations",
            "teacher__discipline_rows",
        )
        .filter(
            django_user=request.user,
            account_type=PortraitUser.AccountType.TEACHER,
        )
        .first()
    )

    if account is None:
        return JsonResponse(
            {"ok": False, "message": "Нет учётной записи преподавателя"},
            status=403,
        )

    if account.teacher_id is None:
        return JsonResponse(
            {"ok": False, "message": "К учётной записи не привязан профиль преподавателя"},
            status=404,
        )

    return JsonResponse({
        "ok": True,
        "data": serialize_teacher(account.teacher),
    })
