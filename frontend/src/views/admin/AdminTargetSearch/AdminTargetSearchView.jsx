import './AdminTargetSearchView.scss';
import StudentService from '@services/StudentService.ts';
import SearchPanel from './SearchPanel.jsx';
import { useState, useMemo } from 'react';
import { defaultQueryOptions } from '@utils/queryConfig';
import { useQuery } from '@tanstack/react-query';
import { DataTable, Empty, Loading, Button } from '../../../components/index.js';
import { Modal } from 'antd';
import { toast } from 'react-toastify';
import { MATCHED_INTEREST_PREVIEW_LIMIT } from '@constants';
import { buildTargetSearchColumns, buildTargetSearchRows } from './buildTargetSearchTable.js';
import { exportTargetSearch } from './exportTargetSearch.js';

const SEARCH_GROUPS = ['competencies', 'motivators', 'values'];

function buildRequirementsInput(params) {
    const requirements = {};

    for (const key of SEARCH_GROUPS) {
        if (!params[key]?.enabled) continue;

        requirements[key] = Object.fromEntries(Object.entries(params[key].values ?? {}).filter(([, level]) => level));
    }

    const activities = params.direction?.values?.activities;
    const courses = params.extra?.values?.course;

    return {
        requirements,
        specialtyActivities: params.direction?.enabled && activities?.length ? activities : undefined,
        courses: params.extra?.enabled && courses?.length ? courses : undefined,
        institution: params.institute ?? undefined,
        projectId: params.projectId ?? undefined,
        projectInput: params.projectInput ?? undefined,
        limit: 100
    };
}

function AdminTargetSearchView() {
    const [selectedRows, setSelectedRows] = useState([]);
    const [exportLoading, setExportLoading] = useState(false);
    const [interestList, setInterestList] = useState(null);
    const [searchRevision, setSearchRevision] = useState(0);
    const [searchInput, setSearchInput] = useState(null);
    const [appliedSearch, setAppliedSearch] = useState(null);
    const tableColumns = useMemo(() => buildTargetSearchColumns(appliedSearch), [appliedSearch]);
    const { data: students, isLoading: loading = false } = useQuery({
        queryKey: ['admin', 'student-search', searchInput],
        queryFn: async () => (await StudentService.getStudentByRequirements(searchInput))?.data?.students,
        enabled: !!searchInput,
        ...defaultQueryOptions,
        gcTime: searchInput?.projectInput ? 0 : defaultQueryOptions.gcTime
    });
    const rows = useMemo(() => (students ? buildTargetSearchRows(students) : undefined), [students]);
    function clearSelection() {
        setSelectedRows([]);
        setInterestList(null);
    }

    function resetSearch() {
        clearSelection();
        setSearchInput(null);
        setAppliedSearch(null);
    }

    function onApply(params) {
        clearSelection();
        setSearchRevision(revision => revision + 1);
        setAppliedSearch(params);
        setSearchInput(buildRequirementsInput(params));
    }

    async function handleExportSelected() {
        if (!selectedRows.length || exportLoading) return;
        setExportLoading(true);
        try {
            await exportTargetSearch(selectedRows, appliedSearch?.projectTitle ?? appliedSearch?.projectInput?.title ?? '');
        } catch (error) {
            toast.error('Не удалось выгрузить выбранных студентов');
        } finally {
            setExportLoading(false);
        }
    }

    function handleCellClick(row, column) {
        if (column.id === 'matchedInterestsPreview' && row.matchedInterests.length > MATCHED_INTEREST_PREVIEW_LIMIT) {
            setInterestList(row.matchedInterests);
        }
    }

    return (
        <div className="AdminTargetView">
            <div className="studentSearch__title">
                <div className="studentSearch__title_main">Панель поиска</div>
                <div className="studentSearch__title_hint">Выберите критерии поиска и нажмите применить</div>
            </div>
            <SearchPanel
                onApply={onApply}
                loading={loading}
                onChange={resetSearch}
            />
            <div className="AdminTargetView__content">
                {rows?.length > 0 && !loading && (
                    <div className="AdminTargetView__export">
                        <Button
                            text={`Выгрузить выбранные (${selectedRows.length})`}
                            disabled={!selectedRows.length}
                            loading={exportLoading}
                            onClick={handleExportSelected}
                        />
                    </div>
                )}
                {loading ? (
                    <Loading
                        type="table"
                        title="Поиск студентов..."
                    />
                ) : rows ? (
                    rows.length ? (
                        <div
                            className="AdminTargetView__content_table"
                            style={{ height: 700, paddingBottom: 20 }}
                        >
                            <DataTable
                                key={searchRevision}
                                rows={rows}
                                columns={tableColumns}
                                rowKey="studentId"
                                pageSize={10}
                                onSelectionChange={setSelectedRows}
                                cellClickHandlers={handleCellClick}
                            />
                        </div>
                    ) : (
                        <Empty
                            type="table"
                            title="Ничего не найдено"
                        />
                    )
                ) : (
                    <></>
                )}
            </div>
            <Modal
                title="Подошедшие интересы"
                open={interestList !== null}
                onCancel={() => setInterestList(null)}
                footer={null}
            >
                <ul>
                    {interestList?.map(interest => (
                        <li key={interest}>{interest}</li>
                    ))}
                </ul>
            </Modal>
        </div>
    );
}

export default AdminTargetSearchView;
