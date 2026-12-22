import './ProjectSelect.scss';
import { useEffect, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Select } from 'antd';
import { ProjectService } from '@services';
import { defaultQueryOptions } from '@utils/queryConfig';

const projectTitleCollator = new Intl.Collator('ru', { sensitivity: 'base', ignorePunctuation: true, numeric: true });

/**
 * @description Селектор проекта Добро.рф с поиском по названию и организации
 * @param {Object} props Параметры компонента
 * @param {Object|null} props.value Выбранный проект { id, title }
 * @param {Function} props.onChange Колбэк выбора: (project|null)
 * @param {number} props.selectWidth Ширина селекта
 */
function ProjectSelect({ value, onChange, selectWidth }) {
    const [search, setSearch] = useState('');
    const [debouncedSearch, setDebouncedSearch] = useState('');

    useEffect(() => {
        const timer = setTimeout(() => setDebouncedSearch(search), 300);
        return () => clearTimeout(timer);
    }, [search]);

    const { data, isFetching } = useQuery({
        queryKey: ['admin', 'project-options', debouncedSearch],
        queryFn: async () => (await ProjectService.getProjects({ q: debouncedSearch, limit: 20 }))?.data,
        ...defaultQueryOptions
    });

    const options = (data ?? []).map(project => ({ value: project.id, label: project.title }));

    // Выбранный проект может отсутствовать в текущей выдаче поиска
    if (value && !options.some(option => option.value === value.id)) {
        options.push({ value: value.id, label: value.title });
    }
    options.sort((a, b) => projectTitleCollator.compare(a.label, b.label));

    return (
        <Select
            style={{ maxWidth: selectWidth ?? 400, minWidth: selectWidth ?? 400 }}
            showSearch
            filterOption={false}
            onSearch={setSearch}
            placeholder="Начните вводить название проекта"
            className="projectSelect"
            value={value?.id ?? undefined}
            options={options}
            loading={isFetching}
            onChange={id => onChange((data ?? []).find(project => project.id === id) ?? null)}
            notFoundContent="Ничего не найдено"
            getPopupContainer={trigger => trigger.parentElement}
        />
    );
}

export default ProjectSelect;
