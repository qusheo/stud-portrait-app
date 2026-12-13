
import { useEffect, useState } from 'react';
import { TeacherService } from '@services';
import './TeacherProfileView.scss';

const formatValue = (value) => {
    if (value === null || value === undefined || value === '') {
        return 'Не указано';
    }

    if (Array.isArray(value)) {
        return value.length
            ? value.map((item) => {
                if (typeof item === 'string' || typeof item === 'number') {
                    return String(item);
                }

                return Object.values(item)
                    .filter(Boolean)
                    .join(' — ');
            })
            : ['Не указано'];
    }

    if (typeof value === 'object') {
        return Object.values(value).filter(Boolean).join(' — ') || 'Не указано';
    }

    return String(value);
};

const InfoItem = ({ label, value }) => (
    <div className="teacher-info-item">
        <span className="teacher-info-label">{label}</span>
        <span className="teacher-info-value">{formatValue(value)}</span>
    </div>
);

const TeacherProfileView = () => {
    const [profile, setProfile] = useState(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState('');

    useEffect(() => {
        let cancelled = false;

        const loadProfile = async () => {
            try {
                setLoading(true);
                setError('');

                const response = await TeacherService.getMyTeacherProfile();
                const data = response?.data?.data ?? response?.data ?? response;

                if (!data || data.ok === false) {
                    throw new Error(data?.message || 'Не удалось загрузить профиль');
                }

                const teacher = data.data ?? data;

                if (!cancelled) {
                    setProfile(teacher);
                }
            } catch (err) {
                if (!cancelled) {
                    setError(
                        err?.message || 'Не удалось загрузить профиль преподавателя'
                    );
                }
            } finally {
                if (!cancelled) {
                    setLoading(false);
                }
            }
        };

        loadProfile();

        return () => {
            cancelled = true;
        };
    }, []);

    if (loading) {
        return (
            <div className="TeacherProfileView-body">
                <p>Загрузка профиля преподавателя...</p>
            </div>
        );
    }

    if (error) {
        return (
            <div className="TeacherProfileView-body">
                <h2>Мой профиль</h2>
                <p className="teacher-profile-error">{error}</p>
            </div>
        );
    }

    if (!profile) {
        return null;
    }

    return (
        <div className="TeacherProfileView-body">
            <h2 className="teacher-profile-heading">Мой профиль</h2>

            <div className="teacher-profile-grid">
                {/* Левая колонка */}
                <section className="teacher-profile-column">
                    <div className="teacher-profile-section">
                        <h3 className="teacher-profile-name">
                            {formatValue(profile.name)}
                        </h3>

                        <p className="teacher-profile-position">
                            {formatValue(profile.position)}
                        </p>

                        <p className="teacher-profile-institution">
                            {formatValue(profile.institution)}
                        </p>
                    </div>

                    <div className="teacher-profile-section">
                        <h3 className="teacher-profile-section-title">
                            Общая информация
                        </h3>

                        <InfoItem
                            label="Учёная степень"
                            value={profile.academic_degree}
                        />

                        <InfoItem
                            label="Учёное звание"
                            value={profile.academic_title}
                        />

                        <InfoItem
                            label="Квалификация"
                            value={profile.qualification}
                        />

                        <InfoItem
                            label="Стаж работы"
                            value={
                                profile.experience !== null &&
                                profile.experience !== undefined
                                    ? `${profile.experience} лет`
                                    : null
                            }
                        />
                    </div>
                </section>

                {/* Правая колонка */}
                <section className="teacher-profile-column">
                    <div className="teacher-profile-section">
                        <h3 className="teacher-profile-section-title">
                            Преподаваемые дисциплины
                        </h3>

                        {Array.isArray(profile.disciplines) &&
                        profile.disciplines.length > 0 ? (
                            <ul className="teacher-profile-list">
                                {profile.disciplines.map((discipline, index) => (
                                    <li key={index}>
                                        {formatValue(discipline)}
                                    </li>
                                ))}
                            </ul>
                        ) : (
                            <p className="teacher-profile-value">Не указано</p>
                        )}
                    </div>

                    <div className="teacher-profile-section">
                        <h3 className="teacher-profile-section-title">
                            Повышение квалификации
                        </h3>

                        {Array.isArray(profile.professional_development) &&
                        profile.professional_development.length > 0 ? (
                            <ul className="teacher-profile-list">
                                {profile.professional_development.map((item, index) => (
                                    <li key={index}>
                                        {formatValue(item)}
                                    </li>
                                ))}
                            </ul>
                        ) : (
                            <p className="teacher-profile-value">Не указано</p>
                        )}
                    </div>

                    <div className="teacher-profile-section">
                        <h3 className="teacher-profile-section-title">
                            Профессиональная переподготовка
                        </h3>

                        {Array.isArray(profile.professional_retraining) &&
                        profile.professional_retraining.length > 0 ? (
                            <ul className="teacher-profile-list">
                                {profile.professional_retraining.map((item, index) => (
                                    <li key={index}>
                                        {formatValue(item)}
                                    </li>
                                ))}
                            </ul>
                        ) : (
                            <p className="teacher-profile-value">Не указано</p>
                        )}
                    </div>
                </section>
            </div>
        </div>
    );
};

export default TeacherProfileView;
