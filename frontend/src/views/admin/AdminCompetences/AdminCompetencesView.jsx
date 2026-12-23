import { useState, React, useRef, cloneElement, useCallback, useEffect } from 'react';
import { useQuery } from '@tanstack/react-query';
import { PieChart, Pie, Tooltip as TooltipRecharts, Legend, ResponsiveContainer } from 'recharts';
import { ArrowUp, ArrowDown } from 'lucide-react';
import Slider from 'rc-slider';
import 'rc-slider/assets/index.css';
import { BarChartByYears, CompRadar, CompetencyTable, CompetencyTable_course, CompetencyTrendLine } from './CompetencesCharts.jsx';
import { toast } from 'react-toastify';
import CompetencySegmentation from './CompetencySegmentation';

import FlexRow, { WRAP } from '@components/FlexRow.jsx';

import Loading from '@components/ui/Loading.jsx';
import Empty from '@components/ui/Empty.jsx';
import FilterHeader from '@components/FilterHeader';

import { COMPETENCIES_NAMES, FIELD_NAMES, MOTIVATORS_NAMES } from '@constants';
import { defaultQueryOptions } from '@utils/queryConfig';
import { AdminService } from '@services';

import './AdminCompetencesView.scss';
import TabButton from '@components/ui/TabButton';
import Tooltip from '@components/ui/Tooltip.jsx';
import DraggablePopover from '@components/ui/DraggablePopover.jsx';

import { useAdminStore, usePageStore } from '@utils/store.jsx';

const p1 = ['#1A1004', '#43150A', '#414E15', '#6D1915', '#72762A', '#939A48', '#6B5725']; //
const p2 = ['#0F0406', '#24050A', '#3E0712', '#301623', '#581A2B', '#63334A', '#946E82']; //
const p3 = ['#562967', '#835BAE', '#B26F69', '#DEA558', '#B598D6', '#F5CC3A', '#FBE23C']; //

const competencyLabels = {
    ...COMPETENCIES_NAMES,
    ...MOTIVATORS_NAMES
};
function toFixed(number, to = 1) {
    return Math.round(number * 10 ** to) / 10 ** to;
}

const getLabel = key =>
    competencyLabels[key] ||
    competencyLabels[key.replace('res_comp_', '').replace('_', ' ')] ||
    key.replace('res_comp_', '').replace('_', ' ');

const Stat = ({ label, value, prev = 0, suffix = '', isGrowth = false, isText = false, note = undefined }) => {
    if (prev === 0) {
        return (
            <div className="stat-block">
                <div className="value">
                    {value}
                    {suffix}
                </div>
                <div className="label">{label}</div>
            </div>
        );
    } else if (isText) {
        return (
            <div className="stat-block">
                <div className="value">
                    {value}
                    {suffix}
                </div>
                <div className="prev-year">
                    прошлый год: {prev}
                    {suffix}
                </div>
                <div className="label">{label}</div>
                {note !== undefined ? <div className="note">{note}</div> : ''}
            </div>
        );
    } else {
        const diff = (((value || 0) - (prev || 0)) / prev) * 100;
        const isUp = diff >= 0;

        return (
            <div className="stat-block">
                <div className={`trend ${isUp ? 'up' : 'down'}`}>
                    {isUp ? <ArrowUp size={16} /> : <ArrowDown size={16} />}
                    {Math.abs(isGrowth ? value : diff).toFixed(1)}%
                </div>
                <div className="value">
                    {value}
                    {suffix}
                </div>
                <div className="prev-year">
                    прошлый год: {prev}
                    {suffix}
                </div>
                <div className="label">{label}</div>
            </div>
        );
    }
};

function BarChartWithTable({ data, year = '2025', yearsOptions = [], filters = {} }) {
    const years = [];
    const yearsMap = {};
    yearsOptions.forEach(item => {
        const yearValue = parseInt(item.value.split('/')[1]);
        years.push(yearValue);
        yearsMap[yearValue] = item.label;
    });

    const [minValue, setMinValue] = useState(Math.min(...years));
    const [maxValue, setMaxValue] = useState(Math.max(...years));

    const grouped = {};
    data.forEach(item => {
        if (!grouped[item.name]) {
            grouped[item.name] = {
                name: item.name,
                displayName: getLabel(item.name)
            };
        }
        grouped[item.name][item.year] = item.average;
    });
    const chartData = Object.values(grouped);
    const tableData = chartData.map(item => ({
        name: item.name,
        displayName: item.displayName,
        prev_score: item[yearsMap[minValue]] ?? 0,
        score: item[yearsMap[maxValue]] ?? 0
    }));
    const colors = ['#658ed0', '#904acc'];

    return (
        <div className="dashboard-chart-row">
            <div style={{ display: 'flex', alignItems: 'center', paddingLeft: 50, maxWidth: '100%', justifyContent: 'space-between' }}>
                <h4 className="section-label">Распределение по компетенциям (средний балл)</h4>
                <div className="slider-wrapper">
                    <Slider
                        range
                        min={Math.min(...years)}
                        max={Math.max(...years)}
                        step={1}
                        value={[minValue, maxValue]}
                        onChange={([min, max]) => {
                            setMinValue(min);
                            setMaxValue(max);
                        }}
                        marks={yearsMap}
                        style={{ width: '90%', marginRight: '50px' }}
                        handleRender={(node, handleProps) => {
                            const isStart = handleProps.index === 0;
                            return cloneElement(node, {
                                style: {
                                    ...node.props.style,
                                    backgroundColor: isStart ? colors[0] : colors[1],
                                    borderColor: isStart ? colors[0] : colors[1]
                                }
                            });
                        }}
                        styles={{
                            rail: {
                                backgroundColor: '#e5e7eb',
                                height: 6
                            },
                            track: {
                                backgroundColor: '#a2bce6',
                                height: 6
                            }
                        }}
                    />
                </div>
            </div>
            <div className="chart-container">
                <BarChartByYears
                    data={chartData}
                    range={[yearsMap[minValue], yearsMap[maxValue]]}
                    colors={colors}
                />
                <div style={{ padding: 5, marginBottom: 20 }}>
                    <CompetencyTable
                        data={tableData}
                        filters={filters}
                        range={[yearsMap[minValue], yearsMap[maxValue]]}
                    />
                </div>
            </div>
        </div>
    );
}
function CompRadarWithTable({ data, filters }) {
    const [open, setOpen] = useState(false);
    const [position, setPosition] = useState({ x: 600, y: 350 });

    return (
        <div>
            <CompRadar data={data} />
            <button
                className="ct-toggle"
                onMouseDown={e => e.stopPropagation()}
                onClick={() => setOpen(!open)}
            >
                {open ? 'Скрыть таблицу' : 'Показать таблицу'}
            </button>
            <div className={`ct-table-wrap ${open ? 'open' : ''}`}></div>
            <DraggablePopover
                open={open}
                onClose={() => setOpen(false)}
                width={600}
                initialPosition={position}
                onPositionChange={pos => setPosition(pos)}
            >
                <CompetencyTable_course
                    data={data}
                    filters={filters}
                />
            </DraggablePopover>
        </div>
    );
}
function YearsSelect({ year, yearsOptions, onChange }) {
    const [isActive, setIsActive] = useState(false);
    const [isFocused, setIsFocused] = useState(false);

    const selectedYear = useRef(year);
    const options = yearsOptions ?? [];

    const onChangeSelect = value => {
        selectedYear.current = parseInt(value);
        onChange(value);
    };

    return (
        <div className="years-select">
            <div className="extra-title">
                <span>за</span>

                <div
                    className="selected-year"
                    onMouseEnter={() => setIsActive(true)}
                    onMouseLeave={() => {
                        if (!isFocused) setIsActive(false);
                    }}
                    onClick={() => setIsActive(true)}
                >
                    {isActive ? (
                        <select
                            value={year}
                            onFocus={() => setIsFocused(true)}
                            onBlur={() => {
                                setIsFocused(false);
                                setIsActive(false);
                            }}
                            onChange={e => onChangeSelect(e.target.value)}
                        >
                            {options.length &&
                                options.map(option => (
                                    <option
                                        key={option.value}
                                        value={option.value}
                                    >
                                        {option.label}
                                    </option>
                                ))}
                        </select>
                    ) : (
                        <span style={{ fontWeight: 600 }}>{year}</span>
                    )}
                </div>

                <span>учебный год</span>
            </div>
        </div>
    );
}
function Dashboard({ data, filters, onYearChange, yearsOptions }) {
    if (!data || !data?.col2) return <Empty title="Нет данных для отображения" />;
    const year = data.year;
    const testedStudents = data.col2.participated?.amount_in ?? 0;
    const studentsAll = data.col2.participated?.students_all;
    const hasPopulation = Number.isFinite(studentsAll) && studentsAll > 0;
    const coverage = hasPopulation ? testedStudents / studentsAll * 100 : null;
    const pieData = hasPopulation ? [
        { name: 'Прошли', value: testedStudents, fill: '#658ed0' },
        { name: 'Не прошли', value: Math.max(studentsAll - testedStudents, 0), fill: 'transparent' }
    ] : [];
    //col2 uni
    const col2_data = { 'header': 'Лидирующий ВУЗ', 'name': data.col2.uni_name, 'score': data.col2.uni_score };

    if (data.col2.uni_place === -1) {
        col2_data['header'] = 'Нет данных за этот год';
        col2_data['name'] = 'Рейтинг';
    } else if (data.col2.uni_place !== 0) {
        col2_data['header'] = 'Рейтинг ВУЗа';
        col2_data['name'] = 'Топ ' + toFixed(data.col2.uni_place, 1).toString() + '%';
    }

    const emptyCompetencies = data.col3.best.val === 0 && data.col3.worst.val === 0;
    
    return (
        <div>
            <div className="dashboard-container">
                <div className="dashboard-title">
                    <p> Статистика </p>
                    <YearsSelect
                        year={`${year - 1}/${year}`}
                        yearsOptions={yearsOptions}
                        onChange={onYearChange}
                    />
                </div>
                <div className="dashboard-grid">
                    {/* Левая колонка */}
                    <div className="col-left">
                        <Stat
                            label="студентов прошли курсы"
                            value={data.col1.courses.val}
                            prev={data.col1.courses.prev}
                            suffix="%"
                        />
                        <Stat
                            label="средний уровень компетенций"
                            value={data.col1.avg_lvl.val}
                            prev={data.col1.avg_lvl.prev}
                        />
                        <span className="line-separator"></span>
                        <Stat
                            label={
                                data.col1.motiv.count.curr !== 0
                                    ? `Наибольший мотиватор (${data.col1.motiv.count.curr}%)*`
                                    : 'Нет данных за этот год'
                            }
                            value={getLabel(data.col1.motiv.name.curr)}
                            prev={
                                data.col1.motiv.count.prev != 0
                                    ? getLabel(data.col1.motiv.name.prev) + ` (${data.col1.motiv.count.prev}%)`
                                    : 0
                            }
                            isText={true}
                            note={'*По доли среди студентов'}
                        />
                        <Stat
                            label={
                                data.col1.demotiv.count.curr !== 0
                                    ? `Наибольший демотиватор (${data.col1.demotiv.count.curr}%)*`
                                    : 'Нет данных за этот год'
                            }
                            value={getLabel(data.col1.demotiv.name.curr)}
                            prev={
                                data.col1.demotiv.count.prev != 0
                                    ? getLabel(data.col1.demotiv.name.prev) + ` (${data.col1.demotiv.count.prev}%)`
                                    : 0
                            }
                            isText={true}
                            note={'*По доли среди студентов'}
                        />
                        <span className="line-separator"></span>

                        <div className="col-center">
                            {data.col2.uni_place !== 0 ? (
                                <Stat
                                    label={col2_data['header']}
                                    value={col2_data['name']}
                                />
                            ) : (
                                <div className="uni-info mb-6">
                                    <h4 className="text-xs uppercase text-gray-400 font-bold">{col2_data['header']}</h4>
                                    <div className="text-xl font-bold text-blue-600">
                                        <Tooltip
                                            text={col2_data['name']}
                                            placement="right"
                                        >
                                            {col2_data['name'].length > 50 ? `${col2_data['name'].substring(0, 50)}...` : col2_data['name']}
                                        </Tooltip>
                                    </div>
                                    <div className="text-sm text-gray-500">{toFixed(col2_data['score'], 1)} баллов (среднее)</div>
                                </div>
                            )}
                            <div className="chart-wrapper">
                                <ResponsiveContainer
                                    debounce={100}
                                    width="100%"
                                    height="300"
                                >
                                    <PieChart>
                                        <Pie
                                            isAnimationActive={false}
                                            data={pieData}
                                            dataKey={'value'}
                                            nameKey={'name'}
                                            innerRadius="75"
                                            outerRadius="95"
                                            startAngle={90}
                                            endAngle={-270}
                                        ></Pie>
                                    </PieChart>
                                </ResponsiveContainer>

                                <div className="absolute-center">
                                    {!hasPopulation ? (
                                        <p>Нет данных о численности</p>
                                    ) : coverage < 1 ? (
                                        <p>&lt;1% студентов прошли тестирование</p>
                                    ) : (
                                        <>
                                            <h2>
                                                {toFixed(
                                                    coverage,
                                                    1
                                                )}
                                                %
                                            </h2>
                                            <p>Студентов прошли тестирование</p>
                                            <p>{testedStudents} из {studentsAll}</p>
                                            {filters?.specialty && <p>От общей численности вуза</p>}
                                            {testedStudents > studentsAll && (
                                                <p>Прошедших тестирование больше указанной численности</p>
                                            )}
                                        </>
                                    )}
                                </div>
                            </div>
                        </div>
                    </div>

                    {/* Правая колонка */}
                    <div className="col-right">
                        <h4 className="text-s uppercase text-gray-400 font-bold mb-6">Компетенции</h4>
                        { emptyCompetencies ? <div>Нет данных за этот год</div> :
                        <div style={{ display: 'flex', whiteSpace: 'wrap', gap: '30px', maxWidth: '900px' }}>
                            <Stat
                                label={`Наиболее развитая. Средний балл: ${data.col3.best.val}`}
                                value={getLabel(data.col3.best.name)}
                                isText={true}
                                prev={
                                    `${getLabel(data.col3.best_prev.name)} (${data.col3.best_prev.val})`
                                }
                            />
                            <div style={{ height: 20 }}></div>
                            <Stat
                                label={`Наименее развитая. Средний балл: ${data.col3.worst.val}`}
                                value={getLabel(data.col3.worst.name)}
                                isText={true}
                                prev={
                                    `${getLabel(data.col3.worst_prev.name)} (${data.col3.worst_prev.val})`
                                }
                            />
                        </div>}
                        <div className="chart-radar">
                            <CompRadarWithTable
                                data={data?.radar}
                                filters={filters}
                            />
                        </div>
                    </div>
                </div>
            </div>
        </div>
    );
}

function AdminCompetencesView() {
    const saveFilters = useAdminStore(state => state.saveFilters);

    const [filters_, setFilters_] = useState(() => {
        const saved = useAdminStore.getState().savedFilters?.Admin;

        return {
            institute: saved?.institute ?? '',
            specialty: saved?.specialty ?? '',
            year: saved?.year ?? ''
        };
    });

    const setPageName = usePageStore(state => state.setPageName);

    const [activeTab, setActiveTab] = useState('dashboard');
    const {
        data: dashboardData,
        isPending: loadingDash,
        error: dashboardError,
        refetch: refetchDashboard
    } = useQuery({
        queryKey: ['admin', 'stats', filters_],
        queryFn: () => AdminService.getDashboardStats(filters_),
        enabled: activeTab === 'dashboard',
        ...defaultQueryOptions
    });
    const { data: yearsCompetencyResult, isPending: loadingAverages } = useQuery({
        queryKey: ['admin', 'competency-average-by-years', filters_.institute, filters_.specialty],
        queryFn: () => AdminService.getCompetencyAverageByYears(filters_.institute, filters_.specialty),
        enabled: activeTab === 'dashboard',
        ...defaultQueryOptions
    });
    const { data: yearsOptions = [], isPending: loadingYears } = useQuery({
        queryKey: ['admin', 'available-years'],
        queryFn: () => AdminService.getAvailableYears(),
        ...defaultQueryOptions
    });
    const {
        data: trendData,
        isPending: loadingTrend
    } = useQuery({
        queryKey: ['admin', 'competency-trend', filters_.institute, filters_.specialty],
        queryFn: () => AdminService.getCompetencyTrendByYear(filters_.institute, filters_.specialty),
        enabled: activeTab === 'graphics' || activeTab === 'segmentation',
        ...defaultQueryOptions
    });
    const yearsCompetencyData = yearsCompetencyResult?.data;

    const updateFilter = useCallback((name, value) => {
        setFilters_(prev => {
            if (prev[name] === value) return prev;

            return {
                ...prev,
                [name]: value,
                ...(name === 'institute' ? { specialty: '' } : {})
            };
        });
    }, []);

    const resetFilters = useCallback(() => {
        setFilters_({ institute: '', specialty: '', year: '' });
    }, []);

    const handleYearChange = useCallback(selectedYear => {
        setFilters_(prev => {
            if (prev.year === selectedYear) return prev;
            return { ...prev, year: selectedYear };
        });
    }, []);

    useEffect(() => {
        saveFilters('Admin', filters_);
    }, [filters_, saveFilters]);

    return (
        <div className="AdminCompetencesView">
            <div className="filters-cont">
                <FilterHeader
                    onFilterChange={updateFilter}
                    filters={filters_}
                    onResetFilters={resetFilters}
                    showYearsSelect={activeTab !== 'dashboard'}
                />
            </div>
            <FlexRow
                margin="0 0 30 0"
                wrap={WRAP.DO}
            >
                <TabButton
                    text={'Дашборд'}
                    onClick={() => setActiveTab('dashboard')}
                    isActive={activeTab === 'dashboard'}
                />
                <TabButton
                    text={'Динамика'}
                    onClick={() => setActiveTab('graphics')}
                    isActive={activeTab === 'graphics'}
                />
                <TabButton
                    text={'Сегментация'}
                    onClick={() => setActiveTab('segmentation')}
                    isActive={activeTab === 'segmentation'}
                />
            </FlexRow>

            {activeTab === 'dashboard' && (
                <>
                    {loadingDash ? (
                        <div className="loading-content">
                            <Loading type="charts" title="Загрузка статистики..." />
                        </div>
                    ) : dashboardError ? (
						<div className="loading-content">
                        	<Empty title="Не удалось загрузить статистику" />
						</div>
                    ) : (
                        <Dashboard
                            data={dashboardData}
                            filters={filters_}
                            onYearChange={handleYearChange}
                            yearsOptions={yearsOptions}
                        />
                    )}
                    {loadingAverages || loadingYears ? (
                        <Loading type="charts" title="Загрузка средних баллов..." />
                    ) : yearsCompetencyData?.length && yearsOptions.length ? (
                        <BarChartWithTable
                            data={yearsCompetencyData}
                            yearsOptions={yearsOptions}
                            filters={filters_}
                        />
                    ) : (
                        <Empty type="charts" />
                    )}
                </>
            )}
            {activeTab === 'graphics' && (
                <>
                    {loadingTrend ? (
						<div className="loading-content">
							<Loading type="charts" title="Загрузка..." />
						</div>
                    ) : (
                        <CompetencyTrendLine
                            data={trendData}
                            loading={loadingTrend}
                        />
                    )}
                </>
            )}
            {activeTab === 'segmentation' && (
                <>{loadingTrend ? <div className="loading-content"><Loading type="charts" title="Загрузка диаграммы..." /></div> : <CompetencySegmentation filters={filters_} />}</>
            )}

        </div>
    );
}
export default AdminCompetencesView;
