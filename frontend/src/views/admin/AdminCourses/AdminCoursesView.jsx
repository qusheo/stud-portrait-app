import './AdminCoursesView.scss';
import { useMemo, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { defaultQueryOptions } from '@utils/queryConfig';
import { AdminService } from '@services';
import { COURSES_NAMES } from '@constants';
import FlexRow, { WRAP } from '@components/FlexRow.jsx';
import ValueCard from '@components/cards/ValueCard.jsx';
import DataTable from '@components/tables/DataTable';
import Button from '@components/ui/Button.jsx';
import Label from '@components/ui/Label.jsx';
import Loading from '@components/ui/Loading.jsx';
import Empty from '@components/ui/Empty.jsx';
import { buildCoursesColumns, buildCoursesRows } from './buildCoursesTable';

const COURSE_PROGRESS_TICKS = [0, 20, 40, 60, 80, 100];

/** Результаты курсов с поиском, числовыми фильтрами и шкалой прогресса. */
function AdminCoursesView() {
    const [selectedIds, setSelectedIds] = useState(new Set());
    const { data, isPending, isFetching, refetch } = useQuery({
        queryKey: ['admin', 'courses-data'],
        queryFn: () => AdminService.getCourses(),
        ...defaultQueryOptions
    });
    const columns = useMemo(() => buildCoursesColumns(), []);
    const rows = useMemo(() => buildCoursesRows(data?.courses), [data?.courses]);
    const selectedRows = rows.filter(row => selectedIds.has(row.course_id));
    const participantCount = new Set((data?.courses ?? []).map(course => course.participant?.part_id).filter(id => id != null)).size;

    const handleRefresh = () => {
        setSelectedIds(new Set());
        refetch();
    };

    if (isPending) {
        return (
            <div className="AdminCoursesView">
                <Loading
                    type="table"
                    title="Загрузка данных по курсам..."
                />
            </div>
        );
    }
    if (!rows.length) {
        return (
            <div className="AdminCoursesView">
                <Empty
                    type="table"
                    title="Результаты образовательных курсов: нет результатов"
                />
            </div>
        );
    }
    return (
        <div className="AdminCoursesView">
            <div className="courses-container">
                <div className="courses-header">
                    <h2>Результаты образовательных курсов</h2>
                    <FlexRow wrap={WRAP.DO}>
                        <Label>
                            Всего записей: {rows.length} • Выбрано: {selectedRows.length}
                        </Label>
                        <Button
                            text={isFetching ? 'Загрузка...' : 'Обновить'}
                            onClick={handleRefresh}
                            disabled={isFetching}
                        />
                    </FlexRow>
                </div>
                <div className="stats-overview">
                    <ValueCard
                        value={participantCount}
                        text="Участников"
                    />
                    <ValueCard
                        value={Object.keys(COURSES_NAMES).length}
                        text="Всего курсов"
                    />
                </div>
                <div className="courses-table">
                    <DataTable
                        columns={columns}
                        rows={rows}
                        rowKey="course_id"
                        _selectedRows={selectedRows}
                        onSelectionChange={selected => setSelectedIds(new Set(selected.map(row => row.course_id)))}
                    />
                </div>
                <div
                    className="courses-progress-legend"
                    aria-label="Шкала прогресса курсов"
                >
                    <span>Прогресс курса</span>
                    <div className="courses-progress-legend__scale">
                        <div
                            className="courses-progress-legend__gradient"
                            aria-hidden="true"
                        />
                        <div className="courses-progress-legend__ticks">
                            {COURSE_PROGRESS_TICKS.map(percent => (
                                <span key={percent}>{percent}%</span>
                            ))}
                        </div>
                    </div>
                </div>
            </div>
        </div>
    );
}

export default AdminCoursesView;
