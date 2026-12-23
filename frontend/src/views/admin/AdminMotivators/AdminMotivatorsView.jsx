import React, { useEffect, useState, useMemo, useRef } from 'react';
import { useQuery } from '@tanstack/react-query';
import Select from 'react-select';
import {
    Cell,
    LineChart,
    Line,
    XAxis,
    YAxis,
    Tooltip,
    Legend,
    ResponsiveContainer,
    BarChart,
    Bar,
    CartesianGrid,
    ReferenceLine
} from 'recharts';

import { toast } from 'react-toastify';

import MotivatorStatistics from '@components/MotivatorStatistics.jsx';
import FilterHeader from '@components/FilterHeader';

import { AdminService } from '@services';
import { COMPETENCIES_NAMES, COURSES_NAMES, LINK_TREE, MOTIVATORS_NAMES } from '@constants';
import { downloadExcelWorkbook } from '@utils/utilities';
import ExcelJS from 'exceljs';

import './AdminMotivatorsView.scss';
import Loading from '@components/ui/Loading';
import Empty from '@components/ui/Empty';

import { useAdminStore } from '@utils/store.jsx';
import { defaultQueryOptions } from '@utils/queryConfig';

const competencyLabels = {
    ...COMPETENCIES_NAMES,
    ...MOTIVATORS_NAMES
};

const getLabel = key =>
    competencyLabels[key] ||
    competencyLabels[key.replace('res_comp_', '').replace('_', ' ')] ||
    key.replace('res_comp_', '').replace('_', ' ');

const formatValue = value => Math.abs(value);
const roundFormat = (value, num) => Number(value.toFixed(num));

const Legendy = ({ selectedCourses, colors }) => (
    <div style={{ marginBottom: '24px', marginLeft: '40px' }}>
        <table style={{ borderCollapse: 'separate', borderSpacing: '20px 8px', fontSize: '13px' }}>
            <thead>
                <tr>
                    <th style={{ marginLeft: '5px', textAlign: 'right', color: '#999', fontWeight: 'normal' }}>Курсы</th>
                    {selectedCourses.map(c => (
                        <th
                            key={c}
                            style={{ textAlign: 'center', fontWeight: 'bold', minWidth: '20px' }}
                        >
                            {c}
                        </th>
                    ))}
                </tr>
            </thead>
            <tbody>
                <tr>
                    <td style={{ textAlign: 'right', fontWeight: '500', color: '#333' }}>Мотиваторы</td>
                    {selectedCourses.map(c => (
                        <td key={c}>
                            <div
                                style={{
                                    width: '12px',
                                    height: '12px',
                                    borderRadius: '1px',
                                    backgroundColor: colors[c].high,
                                    margin: '0 auto'
                                }}
                            />
                        </td>
                    ))}
                </tr>
                <tr>
                    <td style={{ textAlign: 'left', fontWeight: '500', color: '#333' }}>Демотиваторы</td>
                    {selectedCourses.map(c => (
                        <td key={c}>
                            <div
                                style={{
                                    width: '12px',
                                    height: '12px',
                                    borderRadius: '1px',
                                    backgroundColor: colors[c].low,
                                    margin: '0 auto'
                                }}
                            />
                        </td>
                    ))}
                </tr>
            </tbody>
        </table>
    </div>
);

const Tooltippy = ({ active, payload = [], mot = true, label }) => {
    if (!active || !payload.length) return null;

    const filtered = [...payload].sort((a, b) => Math.abs(b.value) - Math.abs(a.value));
    if (!filtered.length) return null;

    return (
        <div className="tooltip">
            {mot ? <p style={{ color: 'rgb(2, 81, 62)' }}>Мотиватор </p> : <p style={{ color: 'rgb(107, 0, 0)' }}>Демотиватор </p>}
            <p style={{ fontWeight: 500 }}>{getLabel(label)}</p>
            <p className="tp-note">Доля студентов: </p>
            {filtered.map((entry, i) => {
                const courseNum = entry.payload[`${entry.dataKey}_course`];
                const color = entry.payload[`${entry.dataKey}_color`];
                return (
                    <div
                        key={i}
                        className="nums"
                    >
                        <div className="flex items-center gap-4">
                            <div
                                className="w-2 h-2 rounded-full"
                                style={{ backgroundColor: color }}
                            />
                            <span>{courseNum} курс: </span>
                            <span
                                className="font-bold"
                                style={{ color }}
                            >
                                {Math.round(entry.value * 10000) / 100}%
                            </span>
                        </div>
                    </div>
                );
            })}
        </div>
    );
};

const COURSES = [1, 2, 3, 4];
const MOTIVATION_LEVELS = [
    { label: 'М', field: 'high', labelClass: 'ct-pos', valueClass: 'mot', checkboxClass: 'box-mot' },
    { label: 'Д', field: 'low', labelClass: 'ct-neg', valueClass: 'demot', checkboxClass: 'box-demot' },
    { label: 'Н', field: 'mid', labelClass: 'ct-mid', valueClass: 'neutral', checkboxClass: 'box-neutral' }
];

function MotTable({ data, currentFilters }) {
    const [tableOpen, setTableOpen] = useState(false);
    const [selected, setSelected] = useState(() => MOTIVATION_LEVELS.map(level => level.label));
    const visibleLevels = MOTIVATION_LEVELS.filter(level => selected.includes(level.label));
    const toggleChoice = label => {
        setSelected(prev => prev.includes(label) ? prev.filter(item => item !== label) : [...prev, label]);
    };

    const exportToExcel = async () => {
        if (!visibleLevels.length) {
            alert('Отсутствуют данные для скачивания.');
            return;
        }
        const excelData = data.flatMap(row =>
            visibleLevels.map(({ label, field }) => ({
                'Показатель': getLabel(row.name),
                'Тип': label,
                ...Object.fromEntries(COURSES.map(course => [`${course} курс`, row[`course_${course}_${field}`] ?? 0])),
                'Все': row[`all_${field}`] ?? 0
            }))
        );

        const header = `${await AdminService.getFilterDescription(currentFilters)} ${currentFilters.year ? `${currentFilters.year} учебный год` : ''}`;
        const workbook = new ExcelJS.Workbook();
        const worksheet = workbook.addWorksheet('Статистика Мотиваторов');
        worksheet.addRow([header]);
        if (excelData.length) {
            worksheet.addRow(Object.keys(excelData[0]));
            excelData.forEach(row => worksheet.addRow(Object.values(row)));
        }
        await downloadExcelWorkbook(workbook, `Статистика_Мотиваторов${currentFilters.year ? `_${currentFilters.year}` : ''}.xlsx`);
    };

    return (
        <div className="table">
            <button
                className="ct-toggle"
                onClick={() => setTableOpen(v => !v)}
            >
                <span className={`ct-arrow ${tableOpen ? 'open' : ''}`}>▼</span>
                {tableOpen ? 'Скрыть таблицу' : 'Таблица'}
            </button>
            <div className={`ct-table-wrap ${tableOpen ? 'open' : ''}`}>
                <div className="table-container">
                    <div className="ct-top">
                        <div className="ct-note">
                            <span className="ct-pos">М</span> - мотиватор, <span> </span>
                            <span className="ct-neg"> Д</span> - демотиватор, <span> </span> <span className="ct-mid"> Н</span> -
                            непроявленный
                        </div>
                        <div className="choice-row">
                            {MOTIVATION_LEVELS.map(({ label, checkboxClass }) => (
                                <label
                                    key={label}
                                    className={checkboxClass}
                                >
                                    <input
                                        type="checkbox"
                                        checked={selected.includes(label)}
                                        onChange={() => toggleChoice(label)}
                                    />{' '}
                                    {label}
                                </label>
                            ))}
                        </div>
                        <button
                            className="btnExcel"
                            onClick={() => exportToExcel()}
                            onMouseOver={e => (e.target.style.backgroundColor = '#15803d')}
                            onMouseOut={e => (e.target.style.backgroundColor = '#16a34a')}
                        >
                            Скачать
                        </button>
                    </div>

                    <table className="ct-table">
                        <thead>
                            <tr>
                                <th
                                    rowSpan={2}
                                    colSpan={1}
                                >
                                    Мотиватор
                                </th>
                                <th></th>
                                <th
                                    rowSpan={1}
                                    colSpan={5}
                                >
                                    Доля студентов
                                </th>
                            </tr>
                            <tr>
                                <th style={{ textAlign: 'right' }}>Курс: </th>
                                {COURSES.map(course => (
                                    <th
                                        key={course}
                                        style={{ textAlign: 'center' }}
                                    >
                                        {course}
                                    </th>
                                ))}
                                <th style={{ textAlign: 'center' }}>Все курсы</th>
                            </tr>
                        </thead>
                        <tbody>
                            {data.map(row =>
                                visibleLevels.map(({ label, field, labelClass, valueClass }, index) => (
                                    <tr key={`${row.name}-${field}`}>
                                        {index === 0 && (
                                            <td
                                                rowSpan={visibleLevels.length}
                                                className="ct-name"
                                                style={{ verticalAlign: 'middle' }}
                                            >
                                                {getLabel(row.name)}
                                            </td>
                                        )}
                                        <td className={labelClass}>{label}</td>
                                        {COURSES.map(course => (
                                            <td
                                                key={course}
                                                className={valueClass}
                                            >
                                                {roundFormat(row[`course_${course}_${field}`], 3)}
                                            </td>
                                        ))}
                                        <td className={valueClass}>{roundFormat(row[`all_${field}`], 3)}</td>
                                    </tr>
                                ))
                            )}
                        </tbody>
                    </table>
                </div>
            </div>
        </div>
    );
}

//до 400 - демотиватор, 600+ мотиватор

function MotivatorCharts({ chart_data, currentFilters }) {
    const [selectedCourses, setSelectedCourses] = useState(COURSES);

    const toggleCourse = course => {
        setSelectedCourses(prev => {
            const next = prev.includes(course) ? prev.filter(c => c !== course) : [...prev, course];
            return next.sort((a, b) => a - b);
        });
    };

    const colors = {
        1: { high: ' #A2CB8B', low: ' #f5cd70' },
        2: { high: ' #81ae71', low: ' #eaa157' },
        3: { high: ' #619257', low: ' #da744a' },
        4: { high: ' #42763f', low: ' #C44545' }
    };
    const processedData_pos = useMemo(() => {
        if (!chart_data) return [];
        return chart_data
            .map(item => {
                const newItem = { ...item };

                //сортировка
                const posValues = selectedCourses
                    .map(c => ({ course: c, val: item[`course_${c}_high`] || 0 }))
                    .sort((a, b) => a.val - b.val);

                let sum = 0;
                posValues.forEach((obj, index) => {
                    sum = sum + obj.val;
                    newItem[`pos_seg_${index}`] = obj.val;
                    newItem[`pos_seg_${index}_course`] = obj.course;
                    newItem[`pos_seg_${index}_color`] = colors[obj.course].high;
                });
                newItem['sum'] = sum;

                return newItem;
            })
            .sort((a, b) => b.sum - a.sum);
    }, [chart_data, selectedCourses]);

    const processedData_neg = useMemo(() => {
        if (!chart_data) return [];
        return chart_data
            .map(item => {
                const newItem = { ...item };

                //сортировка
                const negValues = selectedCourses
                    .map(c => ({ course: c, val: item[`course_${c}_low`] || 0 }))
                    .sort((a, b) => a.val - b.val);

                let sum = 0;
                negValues.forEach((obj, index) => {
                    sum = sum + obj.val;
                    newItem[`neg_seg_${index}`] = obj.val;
                    newItem[`neg_seg_${index}_course`] = obj.course;
                    newItem[`neg_seg_${index}_color`] = colors[obj.course].low;
                });
                newItem['sum'] = sum;

                return newItem;
            })
            .sort((a, b) => b.sum - a.sum); //сорт столбцов
    }, [chart_data, selectedCourses]);

    if (!chart_data || chart_data.length === 0) {
        console.log('MotivatorChart: нет данных');
        return <Empty type="charts" title="Нет данных для отображения" />;
    }

    return (
        <div className="motBarContainer w-full p-4 bg-white">
            <div className="course-filters">
                {COURSES.map(course => (
                    <label
                        key={course}
                        className="filter-item"
                    >
                        <input
                            type="checkbox"
                            checked={selectedCourses.includes(course)}
                            onChange={() => toggleCourse(course)}
                        />
                        <span>{course} Курс</span>
                    </label>
                ))}
            </div>
            <Legendy
                selectedCourses={selectedCourses}
                colors={colors}
            />
            <div>
                <div className="chart-container h-[100px]">
                    <ResponsiveContainer
                        width="100%"
                        height="80%"
                    >
                        <BarChart
                            data={processedData_pos}
                            barGap={-30}
                            margin={{ top: 20, right: 30, left: 20, bottom: 40 }}
                        >
                            <CartesianGrid
                                strokeDasharray="3 3"
                                vertical={false}
                                stroke="#eee"
                            />
                            <XAxis
                                dataKey="name"
                                tickFormatter={getLabel}
                                angle={-45}
                                tickMargin={25}
                                dx={-10}
                                textAnchor={'end'}
                                interval={0}
                                height={80}
                                stroke="#666"
                            />
                            <YAxis
                                tickFormatter={formatValue}
                                stroke="#666"
                                label={{
                                    value: 'Доля студентов',
                                    angle: -90,
                                    position: 'insideLeft',
                                    fontWeight: 500,
                                    fontSize: 11,
                                    fill: '#94a3b8'
                                }}
                            />
                            <Tooltip
                                content={props => (
                                    <Tooltippy
                                        {...props}
                                        mot={true}
                                        wrapperStyle={{ overflow: 'visible', pointerEvents: 'none', zIndex: 9999 }}
                                    />
                                )}
                            />

                            <ReferenceLine
                                y={0}
                                stroke="#333"
                                strokeWidth={1.5}
                            />

                            {selectedCourses.map((_, index) => (
                                <Bar
                                    key={`pos_${index}`}
                                    dataKey={`pos_seg_${index}`}
                                    stackId="positive"
                                    barSize={30}
                                    barGap={5}
                                    strokeWidth={1.5}
                                >
                                    {processedData_pos.map((entry, i) => (
                                        <Cell
                                            key={i}
                                            fill={entry[`pos_seg_${index}_color`]}
                                        />
                                    ))}
                                </Bar>
                            ))}
                        </BarChart>
                    </ResponsiveContainer>
                </div>
                <div className="chart-container h-[100px]">
                    <ResponsiveContainer
                        width="100%"
                        height="80%"
                    >
                        <BarChart
                            data={processedData_neg}
                            barGap={-30}
                            margin={{ top: 10, right: 30, left: 20, bottom: 40 }}
                        >
                            <CartesianGrid
                                strokeDasharray="3 3"
                                vertical={false}
                                stroke="#eee"
                            />
                            <XAxis
                                dataKey="name"
                                tickFormatter={getLabel}
                                angle={-45}
                                tickMargin={25}
                                dx={-10}
                                textAnchor={'end'}
                                interval={0}
                                height={80}
                                stroke="#666"
                            />
                            <YAxis
                                stroke="#666"
                                label={{
                                    value: 'Доля студентов',
                                    angle: -90,
                                    position: 'insideLeft',
                                    fontWeight: 500,
                                    fontSize: 11,
                                    fill: '#94a3b8'
                                }}
                            />
                            <Tooltip
                                content={props => (
                                    <Tooltippy
                                        {...props}
                                        mot={false}
                                        wrapperStyle={{ overflow: 'visible', pointerEvents: 'none', zIndex: 9999 }}
                                    />
                                )}
                            />

                            <ReferenceLine
                                y={0}
                                stroke="#333"
                                strokeWidth={1.5}
                            />

                            {selectedCourses.map((_, index) => (
                                <Bar
                                    key={`neg_${index}`}
                                    dataKey={`neg_seg_${index}`}
                                    stackId="negative"
                                    barSize={30}
                                    strokeWidth={1.5}
                                >
                                    {processedData_neg.map((entry, i) => (
                                        <Cell
                                            key={i}
                                            fill={entry[`neg_seg_${index}_color`]}
                                        />
                                    ))}
                                </Bar>
                            ))}
                        </BarChart>
                    </ResponsiveContainer>
                </div>
            </div>
            <div style={{ margin: 20, marginTop: 0 }}>
                <MotTable
                    data={chart_data}
                    currentFilters={currentFilters}
                />
            </div>
        </div>
    );
}

const EMPTY_FILTERS = { institute: '', specialty: '', year: '' };

function AdminMotivatorsView() {
    const savedY = useRef(0);
    const savedFilters = useAdminStore(state => state.savedFilters.Admin);
    const saveFilters = useAdminStore(state => state.saveFilters);
    const filters = useMemo(() => ({ ...EMPTY_FILTERS, ...savedFilters }), [savedFilters]);

    const {
        data: motivationData,
        isPending: loadingMotDash,
        error
    } = useQuery({
        queryKey: ['admin', 'motivators', filters],
        queryFn: () => AdminService.getMotivationCounts(filters.institute, filters.specialty, filters.year),
        ...defaultQueryOptions
    });

    const updateFilter = (name, value) => {
        if (filters[name] === value) return;
        savedY.current = window.scrollY;
        saveFilters('Admin', { ...filters, [name]: value, ...(name === 'institute' ? { specialty: '' } : {}) });
    };

    useEffect(() => {
        requestAnimationFrame(() => window.scrollTo(0, savedY.current));
    }, [filters]);

    const resetFilters = () => {
        saveFilters('Admin', EMPTY_FILTERS);
    };
    return (
        <div className="AdminMotivatorView">
            <div className="filters-cont">
                <FilterHeader
                    onFilterChange={updateFilter}
                    filters={filters}
                    onResetFilters={resetFilters}
                />
            </div>
            {loadingMotDash ? (
                <div className="loading-content">
                    <Loading type="charts" title="Загрузка диаграммы..." />
                </div>
            ) : error ? (
                <div className="loading-content">
					<Empty />
				</div>
            ) : (
                <>
                    <MotivatorCharts
                        chart_data={motivationData?.data}
                        currentFilters={filters}
                    />
                    <MotivatorStatistics filters={filters} />
                </>
            )}
        </div>
    );
}

export default AdminMotivatorsView;
