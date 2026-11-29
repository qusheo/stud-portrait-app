import { Modal } from 'antd';
import { useNavigate } from 'react-router-dom';
import { Button } from '../../../components';
import { CATEGORY_NAMES, getIndicatorMatches } from './matchingIndicators';
import '@components/ui/StudentModal.scss';

const CATEGORIES = [
    { key: 'competencies', title: 'Компетенции', type: 'competencies' },
    { key: 'motivators', title: 'Мотиваторы', type: 'motivators' },
    { key: 'values', title: 'Ценности', type: 'values' }
];

const formatPercent = value => (value === null || value === undefined ? '—' : `${Math.round(value)}%`);

/**
 * @description Модальное окно с детализацией совпадения студента по показателям.
 * @param {Object} props Параметры компонента.
 * @param {boolean} props.open Управляет отображением окна.
 * @param {Object} props.student Данные подобранного студента.
 * @param {Object} props.sourceValues Показатели исходного студента.
 * @param {Function} props.onClose Обработчик закрытия окна.
 */
function MatchedStudentModal({ open, student, sourceValues, onClose }) {
    const navigate = useNavigate();

    const studentName = student?.studentName || `Студент № ${student?.studentId}`;

    const redirectToPortrait = () => {
        if (student?.studentId) {
            navigate('/admin/portrait', { state: { studentId: student.studentId } });
        }
    };

    return (
        <Modal
            className="StudentModal"
            open={open}
            centered
            footer={null}
            onCancel={onClose}
            title={studentName}
            width={760}
        >
            <div className="StudentModal__body">
                <section className="StudentModal__average">
                    <span>Общее совпадение</span>
                    <strong>{formatPercent(student?.similarity?.overall)}</strong>
                </section>

                <div className="StudentModal__scores">
                    {CATEGORIES.map(({ key, title, type }) => {
                        const items = getIndicatorMatches(student, sourceValues, CATEGORY_NAMES[key]);

                        return (
                            <section
                                key={key}
                                className={`StudentModal__score-section StudentModal__score-section--${type}`}
                            >
                                <h4>
                                    {title} — {formatPercent(student?.similarity?.[key])}
                                </h4>

                                {items.length ? (
                                    <ul>
                                        {items.map(item => (
                                            <li key={item.key}>
                                                <span>{item.name}</span>
                                                <strong>{formatPercent(item.percent)}</strong>
                                            </li>
                                        ))}
                                    </ul>
                                ) : (
                                    <ul>
                                        <span>Нет данных</span>
                                    </ul>
                                )}
                            </section>
                        );
                    })}
                </div>

                <div className="StudentModal__footer">
                    <Button
                        text="Открыть портрет"
                        onClick={redirectToPortrait}
                        disabled={!student?.studentId}
                    />
                </div>
            </div>
        </Modal>
    );
}

export default MatchedStudentModal;
