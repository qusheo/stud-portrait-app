// Сохраняет типы значений Ant Design при выборе через нативный select.
export default ({ options, onChange, value, placeholder, mode, 'aria-label': label }) => (
    <select
        aria-label={label ?? placeholder}
        multiple={mode === 'multiple'}
        value={value ?? ''}
        onChange={event => {
            const selected = Array.from(
                event.target.selectedOptions,
                option => options.find(item => String(item.value) === option.value)?.value
            );
            onChange(mode === 'multiple' ? selected : selected[0]);
        }}
    >
        {mode !== 'multiple' && <option value="" />}
        {options.map(option => (
            <option
                key={option.value}
                value={option.value}
            >
                {option.label}
            </option>
        ))}
    </select>
);
