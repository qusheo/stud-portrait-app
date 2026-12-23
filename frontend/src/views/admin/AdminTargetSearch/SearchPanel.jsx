import './SearchPanel.scss';
import {
    MOTIVATORS_NAMES,
    COMPETENCIES_NAMES,
    VALUES_NAMES,
    DOBRO_THEMES,
    SEARCH_MODES,
    PROJECT_INPUT_FIELDS,
    DEFAULT_SEARCH_INSTITUTION_NAME
} from '@constants';
import Button from '@ui/Button';
import { useEffect, useState } from 'react';
import { defaultQueryOptions } from '@utils/queryConfig';
import { useQuery } from '@tanstack/react-query';
import { Select, Tooltip } from 'antd';
import { ChevronDown, ChevronUp } from 'lucide-react';
import { AdminService, ProjectService } from '@services';
import ProjectSelect from './ProjectSelect.jsx';
import ProjectSourceInput from './ProjectSourceInput.jsx';
import ProjectFeaturePreview from './ProjectFeaturePreview.jsx';

function levelOption(value, label, tooltip) {
    return { value, label, tooltip, title: '' };
}

const COMPETENCY_LEVEL_OPTIONS = [
    levelOption('', 'Не выбрано'),
    levelOption('basic', 'Базовый'),
    levelOption('medium', 'Средний'),
    levelOption('high', 'Высокий')
];

const VALUE_LEVEL_OPTIONS = [
    levelOption('', 'Не выбрано'),
    levelOption('basic', 'Слабовыраженный'),
    levelOption('medium', 'Средний'),
    levelOption('high', 'Высокий')
];

const MOTIVATOR_STATE_OPTIONS = [
    levelOption('', 'Не выбрано'),
    levelOption('demotivator', 'Демотиватор'),
    levelOption('medium', 'Не демотиватор', 'Минимум непроявленный'),
    levelOption('motivator', 'Мотиватор')
];

// Уровни пресета (medium/high) -> варианты формы для мотиваторов
const PRESET_MOTIVATOR_LEVELS = { medium: 'medium', high: 'motivator' };

// Дополнительные фильтры за сворачиваемой надписью
const PRESET_GROUPS = ['competencies', 'motivators', 'values'];

function sortedActivities({ specialtyActivities = [] }) {
    return [...specialtyActivities].sort((a, b) => {
        if (a.value === b.value) return 0;
        if (a.value === 'other') return 1;
        if (b.value === 'other') return -1;
        return a.label.localeCompare(b.label, 'ru');
    });
}

function SearchPanel({ onApply, loading, onChange }) {
    const [selectedInstitute, setInstitute] = useState(undefined);

    const [mode, setMode] = useState(null);
    const [theme, setTheme] = useState(null);
    const [selectedProject, setSelectedProject] = useState(null);
    const [projectInput, setProjectInput] = useState(null);
    const [showDetails, setShowDetails] = useState(false);
    const isTextSource = mode === 'free_topic' || mode === 'university_passport';
    const sourceReady =
        mode === 'free_topic'
            ? PROJECT_INPUT_FIELDS.filter(({ required }) => required).every(({ key }) => projectInput?.[key]?.trim())
            : PROJECT_INPUT_FIELDS.some(({ key }) => projectInput?.[key]?.trim());

    const { data: baseOptions } = useQuery({
        queryKey: ['admin', 'filter-options'],
        queryFn: async () => (await AdminService.getFilterOptions()).data,
        enabled: true,
        ...defaultQueryOptions
    });
    const instituteOptions = () => baseOptions?.institutes ?? [];
    const institute =
        selectedInstitute === undefined
            ? baseOptions?.institutes.find(option => option.label === DEFAULT_SEARCH_INSTITUTION_NAME)?.value
            : selectedInstitute;

    const { data: activities = [], isLoading: loadingActivities } = useQuery({
        queryKey: ['admin', 'filter-options', 'specialties', institute],
        queryFn: async () => (await AdminService.getFilterOptions(institute)).data,
        ...defaultQueryOptions,
        select: sortedActivities,
        enabled: mode === 'free' && Boolean(institute)
    });

    // Пресет требований К–М–Ц: отдельный запрос при выборе темы или проекта
    const presetKey = mode === 'project' ? selectedProject?.id : theme;
    const {
        data: preset,
        isFetching: loadingPreset,
        error: presetError
    } = useQuery({
        queryKey: ['admin', 'project-preset', mode, presetKey],
        queryFn: async () =>
            (await ProjectService.getProjectPresets(mode === 'project' ? { projectId: selectedProject.id } : { theme }))?.data,
        enabled: (mode === 'theme' && Boolean(theme)) || (mode === 'project' && Boolean(selectedProject)),
        ...defaultQueryOptions
    });

    const requirementFilters = [
        {
            key: 'competencies',
            name: 'Компетенции',
            options: COMPETENCY_LEVEL_OPTIONS,
            items: Object.keys(COMPETENCIES_NAMES).map(key => ({
                value: key,
                label: COMPETENCIES_NAMES[key]
            }))
        },
        {
            key: 'motivators',
            name: 'Мотиваторы',
            options: MOTIVATOR_STATE_OPTIONS,
            items: Object.keys(MOTIVATORS_NAMES).map(key => ({
                value: key,
                label: MOTIVATORS_NAMES[key]
            }))
        },
        {
            key: 'values',
            name: 'Ценности',
            options: VALUE_LEVEL_OPTIONS,
            items: Object.keys(VALUES_NAMES).map(key => ({
                value: key,
                label: VALUES_NAMES[key]
            }))
        }
    ];
    const studyFilters = [
        {
            key: 'extra',
            name: 'Курс',
            items: [
                {
                    value: 'course',
                    type: 'multiple',
                    options: [1, 2, 3, 4].map(c => ({ value: c, label: c.toString() }))
                }
            ]
        },
        {
            key: 'direction',
            name: 'Направление',
            items: [{ value: 'activities', type: 'multiple', options: activities, loading: loadingActivities }]
        }
    ];
    const searchItems = [...requirementFilters, ...studyFilters];

    function initialChecked() {
        return Object.fromEntries(searchItems.map(item => [item.key, false]));
    }

    function initialValues() {
        return Object.fromEntries(
            searchItems.map(item => [
                item.key,
                Object.fromEntries(item.items.map(option => [option.value, option.type === 'multiple' ? [] : null]))
            ])
        );
    }

    const [checked, setChecked] = useState(initialChecked);
    const [values, setValues] = useState(initialValues);
    const hasCriteria = Object.values(checked).some(Boolean);

    // Пресет только заполняет форму: дальше пользователь корректирует значения
    function applyPreset(requirements, replace = false) {
        setValues(prev => {
            const next = { ...prev };
            for (const group of PRESET_GROUPS) {
                const presetValues = requirements?.[group] ?? {};
                next[group] = {
                    ...(replace ? {} : prev[group]),
                    ...(group === 'motivators'
                        ? Object.fromEntries(
                              Object.entries(presetValues).map(([code, level]) => [code, PRESET_MOTIVATOR_LEVELS[level] ?? level])
                          )
                        : presetValues)
                };
            }
            return next;
        });

        setChecked(prev => {
            const next = { ...prev };
            for (const group of PRESET_GROUPS) {
                const hasValues = Object.keys(requirements?.[group] ?? {}).length > 0;
                if (hasValues || replace) next[group] = hasValues;
            }
            return next;
        });
    }

    useEffect(() => {
        if (preset?.requirements) {
            applyPreset(preset.requirements);
            setShowDetails(true);
        }
    }, [preset, presetKey]);

    function resetDetailFilters() {
        setChecked(initialChecked());
        setValues(initialValues());
        onChange?.();
    }

    function onChangeMode(value) {
        setMode(value || null);
        setTheme(null);
        setSelectedProject(null);
        setProjectInput(null);
        resetDetailFilters();
        if (value === 'free') {
            setShowDetails(true);
        }
    }

    function handleSourceAnalysis(analysis) {
        setProjectInput(analysis.project_input);
        applyPreset(analysis.requirements, true);
        setShowDetails(true);
    }

    function handleSourceInputChange(input) {
        setProjectInput(input);
        if (!input) resetDetailFilters();
        else onChange?.();
    }

    function toggleItem(key) {
        setChecked(prev => ({
            ...prev,
            [key]: !prev[key]
        }));
    }

    function onChangeItems(groupKey, itemKey, value) {
        setValues(prev => ({
            ...prev,
            [groupKey]: {
                ...prev[groupKey],
                [itemKey]: value
            }
        }));
    }

    function handleApply() {
        setShowDetails(false);
        const result = Object.fromEntries(searchItems.map(item => [item.key, { enabled: checked[item.key], values: values[item.key] }]));

        onApply?.({
            ...result,
            institute,
            projectId: mode === 'project' ? selectedProject?.id : undefined,
            projectTitle: mode === 'project' ? selectedProject?.title : projectInput?.title,
            projectInput: isTextSource ? projectInput : undefined
        });
    }

    const canShowDetails = Boolean(
        mode && (mode !== 'theme' || theme) && (mode !== 'project' || selectedProject) && (!isTextSource || sourceReady)
    );
    const canApply = Boolean(institute && !loadingPreset && (isTextSource ? sourceReady : canShowDetails && (selectedProject || hasCriteria)));

    function renderItem(item) {
        return (
            <div
                className={`searchItem ${checked[item.key] ? 'searchItem--active' : ''}`}
                key={item.key}
            >
                <div className="searchItem__main">
                    <label className="searchItem__checkbox">
                        <input
                            type="checkbox"
                            checked={checked[item.key]}
                            onChange={() => toggleItem(item.key)}
                            disabled={!institute}
                        />

                        <span className="searchItem__checkmark" />

                        <span className="searchItem__title">{item.name}</span>
                    </label>
                </div>

                {checked[item.key] && (
                    <div className="searchItem__options">
                        {item.items.length > 0 ? (
                            item.items.map(option => (
                                <div
                                    className="itemOption"
                                    key={option.value}
                                >
                                    {option.label && (
                                        <span
                                            className="itemOption__label"
                                            title={option.label}
                                        >
                                            {option.label}
                                        </span>
                                    )}

                                    {option.type === 'multiple' ? (
                                        <Select
                                            mode="multiple"
                                            aria-label={item.name}
                                            allowClear
                                            showSearch
                                            maxTagCount={'responsive'}
                                            placeholder="Выберите значения..."
                                            className="itemOption__select"
                                            value={values[item.key][option.value] || []}
                                            options={option.options}
                                            optionFilterProp="label"
                                            loading={option.loading}
                                            onChange={selected => onChangeItems(item.key, option.value, selected)}
                                            notFoundContent="Ничего не найдено"
                                            getPopupContainer={trigger => trigger.parentElement}
                                        />
                                    ) : (
                                        <Select
                                            allowClear
                                            placeholder="Не выбрано"
                                            className="itemOption__select"
                                            value={values[item.key][option.value] ?? ''}
                                            onChange={value => onChangeItems(item.key, option.value, value || null)}
                                            notFoundContent="Ничего не найдено"
                                            getPopupContainer={trigger => trigger.parentElement}
                                            options={item.options}
                                            optionRender={({ data, label }) =>
                                                data.tooltip ? (
                                                    <Tooltip
                                                        title={data.tooltip}
                                                        placement="right"
                                                    >
                                                        <div>{label}</div>
                                                    </Tooltip>
                                                ) : (
                                                    label
                                                )
                                            }
                                        />
                                    )}
                                </div>
                            ))
                        ) : (
                            <span className="searchItem__empty">Нет доступных параметров</span>
                        )}
                    </div>
                )}
            </div>
        );
    }

    return (
        <div className="searchPanel">
            <div className="searchPanel__content">
                <div className="input_institute">
                    <span className="input_institute_label">ВУЗ</span>
                    <Select
                        showSearch
                        placeholder="Выберите Вуз"
                        className="itemOption__select"
                        value={institute ?? ''}
                        onChange={value => {
                            setInstitute(value);
                            onChangeItems('direction', 'activities', []);
                            onChange?.();
                        }}
                        notFoundContent="Ничего не найдено"
                        getPopupContainer={trigger => trigger.parentElement}
                        options={instituteOptions()}
                        status={!institute ? 'error' : undefined}
                        prefix={!institute ? '*' : undefined}
                        optionFilterProp="label"
                    />
                </div>
                <div className="input_institute">
                    <span className="input_institute_label">Режим поиска</span>
                    <Select
                        placeholder="Свободный выбор"
                        className="itemOption__select"
                        value={mode ?? undefined}
                        onChange={onChangeMode}
                        options={SEARCH_MODES}
                        getPopupContainer={trigger => trigger.parentElement}
                    />
                </div>
                {mode === 'theme' && (
                    <div className="input_institute">
                        <span className="input_institute_label">Категория Добро.рф</span>
                        <Select
                            showSearch
                            placeholder="Выберите категорию"
                            className="itemOption__select"
                            value={theme ?? undefined}
                            onChange={value => {
                                setTheme(value || null);
                                resetDetailFilters();
                            }}
                            options={DOBRO_THEMES}
                            optionFilterProp="label"
                            loading={loadingPreset}
                            getPopupContainer={trigger => trigger.parentElement}
                        />
                    </div>
                )}
                {mode === 'project' && (
                    <div className="input_institute">
                        <span className="input_institute_label">Проект Добро.рф</span>
                        <ProjectSelect
                            className="itemOption__select"
                            value={selectedProject}
                            onChange={project => {
                                setSelectedProject(project);
                                resetDetailFilters();
                            }}
                        />
                    </div>
                )}
                {isTextSource && (
                    <ProjectSourceInput
                        key={mode}
                        mode={mode}
                        onAnalyze={handleSourceAnalysis}
                        onInputChange={handleSourceInputChange}
                    />
                )}
                {mode === 'project' && selectedProject && (
                    <div aria-live="polite">
                        {loadingPreset && <p>Анализируем признаки проекта…</p>}
                        {presetError && <p role="alert">Не удалось загрузить предварительный анализ проекта. Требования можно задать вручную.</p>}
                        {!loadingPreset && preset?.profile?.project_id === selectedProject.id && (
                            <ProjectFeaturePreview profile={preset.profile} />
                        )}
                    </div>
                )}
                {(preset || (isTextSource && projectInput)) && (
                    <div className="searchPanel__hint">Проверьте предложенные требования. Их можно изменить перед поиском.</div>
                )}
                <div
                    className="searchPanel__bottom"
                    style={{ justifyContent: canShowDetails ? 'space-between' : 'flex-end' }}
                >
                    {canShowDetails && (
                        <div
                            className="searchPanel__detailsToggle"
                            onClick={() => setShowDetails(prev => !prev)}
                        >
                            {showDetails ? 'Скрыть дополнительные фильтры' : 'Показать дополнительные фильтры'}
                            {showDetails ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
                        </div>
                    )}

                    <Button
                        text="Применить"
                        type="accept"
                        onClick={handleApply}
                        loading={loading}
                        disabled={!canApply}
                        tooltip={!canApply ? 'Выберите параметры' : undefined}
                    />
                </div>
                {canShowDetails && showDetails && (
                    <>
                        {requirementFilters.map(renderItem)}
                        <div className="searchPanel__studyFilters">
                            {studyFilters.filter(item => item.key !== 'direction' || mode === 'free').map(renderItem)}
                        </div>
                    </>
                )}
            </div>
        </div>
    );
}

export default SearchPanel;
