import React, { useEffect, useMemo, useState } from 'react';
import { useLocation } from 'react-router-dom';

import { StudentService } from '@services';
import { useUserStore } from '../../user/store/userStore.js';
import Loading from '@components/ui/Loading';
import Empty from '@components/ui/Empty';

import './StudentSectionView.scss';

const STUDENT_SECTIONS = {
    '/student/education': {
        title: 'Образование',
        description: 'Информация об образовании и академической успеваемости студента.'
    },
    '/student/matching/students': {
        title: 'Подбор студентов',
        description: 'Подбор студентов для совместной проектной деятельности.'
    },
    '/student/matching/teachers': {
        title: 'Подбор преподавателя',
        description: 'Поиск преподавателя для сопровождения проекта.'
    },
    '/student/projects': {
        title: 'Каталог проектов',
        description: 'Каталог доступных социальных проектов.'
    },
    '/student/projects/my': {
        title: 'Мои проекты',
        description: 'Проекты, в которых участвует студент.'
    },
    '/student/projects/create': {
        title: 'Создать проект',
        description: 'Создание нового проекта.'
    },
    '/student/students': {
        title: 'Студенты',
        description: 'Просмотр профилей других студентов.'
    },
    '/student/teachers': {
        title: 'Преподаватели',
        description: 'Просмотр профилей преподавателей.'
    }
};

const EDUCATION_FIELDS = [
    { key: 'institution', label: 'Учебное заведение' },
    { key: 'specialty', label: 'Специальность / направление' },
    { key: 'edu_level', label: 'Уровень образования' },
    { key: 'study_form', label: 'Форма обучения' },
    { key: 'course_num', label: 'Текущий курс', format: value => `${value} курс` }
];

const PERFORMANCE_COLUMNS = [
    { key: 'current', label: 'Текущая успеваемость' },
    { key: 'digital', label: 'Цифровая культура' },
    { key: 'main', label: 'Основная аттестация' },
    { key: 'first_retake', label: 'Первая пересдача' },
    { key: 'second_retake', label: 'Вторая пересдача' },
    { key: 'grade_retake', label: 'Пересдача на повышение оценки' },
    { key: 'final', label: 'Итоговая оценка' }
];

const hasValue = value => value !== null && value !== undefined && value !== '';

const formatValue = value => {
    if (!hasValue(value)) return '—';

    if (typeof value === 'number') {
        return Number.isInteger(value)
            ? String(value)
            : value.toLocaleString('ru-RU', { maximumFractionDigits: 2 });
    }

    return value;
};

function StudentEducationView() {
    const participantId = useUserStore(state => state.participantId);

    const [data, setData] = useState(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState('');

    useEffect(() => {
        let cancelled = false;

        const loadEducation = async () => {
            if (!participantId) {
                setError('Не удалось определить учётную запись студента.');
                setLoading(false);
                return;
            }

            setLoading(true);
            setError('');

            try {
                const response = await StudentService.getStudentEducation(participantId);

                if (!cancelled) {
                    setData(response);
                }
            } catch (requestError) {
                if (!cancelled) {
                    setError(
                        requestError?.message ||
                        'Не удалось загрузить сведения об образовании.'
                    );
                }
            } finally {
                if (!cancelled) {
                    setLoading(false);
                }
            }
        };

        loadEducation();

        return () => {
            cancelled = true;
        };
    }, [participantId]);

    const student = data?.student;
    const educationHistory = data?.education_history ?? [];
    const performances = data?.performances ?? [];

    const performancesByYear = useMemo(() => {
        const grouped = performances.reduce((accumulator, performance) => {
            const year = performance.year || 'Учебный год не указан';

            if (!accumulator[year]) {
                accumulator[year] = [];
            }

            accumulator[year].push(performance);
            return accumulator;
        }, {});

        return Object.entries(grouped).sort(([first], [second]) =>
            second.localeCompare(first)
        );
    }, [performances]);

    const visiblePerformanceColumns = PERFORMANCE_COLUMNS.filter(column =>
        performances.some(performance => hasValue(performance[column.key]))
    );

    if (loading) {
        return (
            <div className="StudentEducation">
                <Loading type="charts" title="Загрузка образования и успеваемости..." />
            </div>
        );
    }

    if (error) {
        return (
            <div className="StudentEducation">
                <div className="StudentEducation__header">
                    <h1>Образование</h1>
                </div>
                <div className="StudentEducation__message" role="alert">
                    {error}
                </div>
            </div>
        );
    }

    if (!data || !student) {
        return (
            <div className="StudentEducation">
                <Empty title="Данные об образовании не найдены." />
            </div>
        );
    }

    return (
        <main className="StudentEducation">
            <header className="StudentEducation__header">
                <h1>Образование</h1>
                <p>
                    Сведения об учебном заведении, образовательной программе
                    и академической успеваемости.
                </p>
            </header>

            <section className="StudentEducation__card">
                <div className="StudentEducation__section-header">
                    <h2>Общие сведения об образовании</h2>
                </div>

                <div className="StudentEducation__info-grid">
                    {EDUCATION_FIELDS.map(field => {
                        const value = student[field.key];

                        return (
                            <div className="StudentEducation__info-item" key={field.key}>
                                <span className="StudentEducation__label">
                                    {field.label}
                                </span>
                                <span className="StudentEducation__value">
                                    {hasValue(value)
                                        ? field.format
                                            ? field.format(value)
                                            : formatValue(value)
                                        : 'Не указано'}
                                </span>
                            </div>
                        );
                    })}
                </div>
            </section>

            <section className="StudentEducation__card">
                <div className="StudentEducation__section-header">
                    <h2>История обучения</h2>
                    <span className="StudentEducation__count">
                        {educationHistory.length}
                    </span>
                </div>

                {educationHistory.length > 0 ? (
                    <div className="StudentEducation__history">
                        {educationHistory.map((item, index) => (
                            <article
                                className="StudentEducation__history-item"
                                key={`${item.year}-${index}`}
                            >
                                <div className="StudentEducation__history-year">
                                    {formatValue(item.year)}
                                </div>
                                <div className="StudentEducation__history-details">
                                    <strong>{formatValue(item.institution)}</strong>
                                    <span>{formatValue(item.specialty)}</span>
                                    <span>
                                        {formatValue(item.edu_level)}
                                        {hasValue(item.study_form)
                                            ? ` · ${item.study_form}`
                                            : ''}
                                    </span>
                                    {hasValue(item.result_course) && (
                                        <span>
                                            {item.result_course} курс по записи результатов
                                        </span>
                                    )}
                                </div>
                            </article>
                        ))}
                    </div>
                ) : (
                    <p className="StudentEducation__empty">
                        История обучения пока не заполнена.
                    </p>
                )}
            </section>

            <section className="StudentEducation__card">
                <div className="StudentEducation__section-header">
                    <div>
                        <h2>Академическая успеваемость</h2>
                        <p>
                            Результаты по дисциплинам, аттестациям и пересдачам.
                        </p>
                    </div>
                    <span className="StudentEducation__count">
                        {performances.length}
                    </span>
                </div>

                {performancesByYear.length > 0 ? (
                    <div className="StudentEducation__years">
                        {performancesByYear.map(([year, rows]) => (
                            <div className="StudentEducation__year" key={year}>
                                <h3>{year}</h3>

                                {visiblePerformanceColumns.length > 0 ? (
                                    <div className="StudentEducation__table-wrap">
                                        <table className="StudentEducation__table">
                                            <thead>
                                                <tr>
                                                    <th>Дисциплина</th>
                                                    {visiblePerformanceColumns.map(column => (
                                                        <th key={column.key}>
                                                            {column.label}
                                                        </th>
                                                    ))}
                                                </tr>
                                            </thead>
                                            <tbody>
                                                {rows.map((row, index) => (
                                                    <tr key={row.id ?? `${year}-${index}`}>
                                                        <td className="StudentEducation__discipline">
                                                            {formatValue(row.discipline)}
                                                        </td>
                                                        {visiblePerformanceColumns.map(column => (
                                                            <td key={column.key}>
                                                                {formatValue(row[column.key])}
                                                            </td>
                                                        ))}
                                                    </tr>
                                                ))}
                                            </tbody>
                                        </table>
                                    </div>
                                ) : (
                                    <p className="StudentEducation__empty">
                                        Записи об оценках за этот период не заполнены.
                                    </p>
                                )}
                            </div>
                        ))}
                    </div>
                ) : (
                    <p className="StudentEducation__empty">
                        Сведения об академической успеваемости отсутствуют.
                    </p>
                )}
            </section>
        </main>
    );
}

export default function StudentSectionView() {
    const location = useLocation();
    const section = STUDENT_SECTIONS[location.pathname];

    if (!section) {
        return null;
    }

    if (location.pathname === '/student/education') {
        return <StudentEducationView />;
    }

    return (
        <div className="StudentSection">
            <h1>{section.title}</h1>
            <p>{section.description}</p>
            <p>Раздел находится в разработке.</p>
        </div>
    );
}
