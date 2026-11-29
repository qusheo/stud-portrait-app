import { Modal } from 'antd';
import { useNavigate } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { StudentService, TeacherService } from '@services';
import { defaultQueryOptions } from '@utils/queryConfig';
import LoadingSpinner from '@components/ui/LoadingSpinner';
import { Button } from '../../../components';
import '@components/ui/StudentModal.scss';
import './PersonDetailsModal.scss';

const STUDENT_FIELDS = [
    ['ID РСВ', student => student.rsv_id],
    ['Пол', student => student.gender],
    ['Учебное заведение', student => student.institution],
    ['Уровень образования', student => student.edu_level],
    ['Курс', student => student.current_course],
    ['Форма обучения', student => student.study_form],
    ['Специальность', student => student.specialty]
];

const TEACHER_FIELDS = [
    ['Пол', teacher => teacher.gender],
    ['Должность', teacher => teacher.position],
    ['Дисциплины', teacher => teacher.disciplines],
    ['Образовательная организация', teacher => teacher.institution],
    ['Уровень образования', teacher => teacher.edu_level],
    ['Учёная степень', teacher => teacher.academic_degree],
    ['Учёное звание', teacher => teacher.academic_title],
    ['Квалификация', teacher => teacher.qualification],
    ['Стаж работы', teacher => (teacher.experience ? `${teacher.experience} лет` : null)]
];

const formatValue = value => (value === null || value === undefined || value === '' ? '—' : value);

const renderValue = value => {
    if (Array.isArray(value)) {
        if (value.length === 0) return '—';

        return (
            <ul className="PersonDetailsModal__list">
                {value.map((item, index) => (
                    <li key={index}>{item}</li>
                ))}
            </ul>
        );
    }

    return formatValue(value);
};

/**
 * @description Модальное окно с общими сведениями о выбранном студенте или преподавателе.
 * @param {Object} props Параметры компонента.
 * @param {boolean} props.open Управляет отображением окна.
 * @param {Object} props.person Выбранная персона ({ type: 'student' | 'teacher', id, name }).
 * @param {Function} props.onClose Обработчик закрытия окна.
 */
function PersonDetailsModal({ open, person, onClose }) {
    const navigate = useNavigate();
    const isStudent = person?.type === 'student';

    const { data, isPending } = useQuery({
        queryKey: ['person-details', person?.type, person?.id],
        queryFn: async () => {
            const response = isStudent
                ? await StudentService.getStudentById(person.id)
                : await TeacherService.getTeacherById(person.id);

            return response.data;
        },
        enabled: open && Boolean(person?.id),
        ...defaultQueryOptions
    });

    const fields = isStudent ? STUDENT_FIELDS : TEACHER_FIELDS;
    const title = data?.name || data?.stud_name || person?.name || (isStudent ? 'Студент' : 'Преподаватель');

    const redirectToPortrait = () => {
        if (!person?.id) return;

        navigate('/admin/portrait', {
            state: isStudent ? { studentId: person.id } : { teacherId: person.id }
        });
    };

    return (
        <Modal
            className="StudentModal"
            open={open}
            centered
            footer={null}
            onCancel={onClose}
            title={title}
            width={760}
        >
            <div className="StudentModal__body">
                <section>
                    <h3>Общие сведения</h3>

                    {isPending ? (
                        <LoadingSpinner small />
                    ) : (
                        <dl className="StudentModal__info">
                            {fields.map(([label, getValue]) => (
                                <div
                                    className="StudentModal__info-item"
                                    key={label}
                                >
                                    <dt>{label}</dt>
                                    <dd>{renderValue(getValue(data ?? {}))}</dd>
                                </div>
                            ))}
                        </dl>
                    )}
                </section>

                <div className="StudentModal__footer">
                    <Button
                        text="Открыть портрет"
                        onClick={redirectToPortrait}
                        disabled={!person?.id}
                    />
                </div>
            </div>
        </Modal>
    );
}

export default PersonDetailsModal;
