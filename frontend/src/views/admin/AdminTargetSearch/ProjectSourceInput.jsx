import './ProjectSourceInput.scss';
import { useState } from 'react';
import { useMutation } from '@tanstack/react-query';
import { Input } from 'antd';
import { PROJECT_INPUT_FIELDS } from '@constants';
import { ProjectService } from '@services';
import Button from '@ui/Button';
import ProjectFeaturePreview from './ProjectFeaturePreview.jsx';

/**
 * @description Загрузка паспорта и проверка полей, используемых в подборе.
 * @param {{mode: string, onAnalyze: Function, onInputChange: Function}} props
 */
function ProjectSourceInput({ mode, onAnalyze, onInputChange }) {
    const isPassport = mode === 'university_passport';
    const [file, setFile] = useState(null);
    const [draft, setDraft] = useState({ source_kind: mode });
    const [preview, setPreview] = useState(null);
    const { mutate, reset, isPending, error } = useMutation({
        mutationFn: async () => {
            const response = isPassport ? await ProjectService.analyzePassport(file) : await ProjectService.analyzeFreeTopic(draft);
            return response.data;
        }
    });

    function analyze() {
        if (!isPassport && !hasRequiredFields) return;
        mutate(undefined, {
            onSuccess: result => {
                setPreview(result);
                setDraft(result.project_input);
                onAnalyze(result);
            }
        });
    }

    function changeFile(nextFile) {
        setFile(nextFile);
        setDraft({ source_kind: mode });
        setPreview(null);
        onInputChange(null);
        reset();
    }

    function changeField(key, value) {
        const next = { ...draft, [key]: value };
        setDraft(next);
        if (isPassport) {
            if (preview) onInputChange(next);
        } else {
            setPreview(null);
            onInputChange(null);
            reset();
        }
    }

    const hasRequiredFields = PROJECT_INPUT_FIELDS.filter(({ required }) => required).every(({ key }) => draft[key]?.trim());
    const fields = PROJECT_INPUT_FIELDS.filter(({ passportOnly }) => isPassport || !passportOnly);

    return (
        <div className="projectSourceInput">
            {isPassport && (
                <label className="projectSourceInput__field">
                    Паспорт проекта
                    <input
                        type="file"
                        accept=".docx,.pdf,.txt,.md"
                        disabled={isPending}
                        onChange={event => changeFile(event.target.files[0] ?? null)}
                    />
                    <small>DOCX, PDF с текстом, TXT или MD. До 10 МиБ.</small>
                </label>
            )}
            {(!isPassport || preview) && (
                <div className="projectSourceInput__fields">
                    {preview && <p>Проверьте поля и при необходимости исправьте текст перед поиском.</p>}
                    {fields.map(({ key, label, required }) => (
                        <label
                            key={key}
                            className="projectSourceInput__field"
                        >
                            <span>
                                {label}
                                {!isPassport && required && <span aria-hidden="true"> *</span>}
                            </span>
                            <Input.TextArea
                                aria-label={label}
                                required={!isPassport && required}
                                autoSize={{ minRows: 1, maxRows: 5 }}
                                value={draft[key] ?? ''}
                                onChange={event => changeField(key, event.target.value)}
                                disabled={isPending}
                            />
                        </label>
                    ))}
                </div>
            )}
            {(!isPassport || !preview) && (
                <Button
                    text={isPassport ? 'Прочитать паспорт' : 'Проанализировать тему'}
                    onClick={analyze}
                    loading={isPending}
                    disabled={isPassport ? !file : !hasRequiredFields}
                />
            )}
            {error && <p role="alert">{error.message}</p>}
            {preview && (
                <div>
                    <ProjectFeaturePreview profile={preview.profile} />
                    {preview.org_recommended_theme_2025_2026 && <p>Тема ОРГ 2025/2026 — {preview.org_recommended_theme_2025_2026}</p>}
                    {preview.warnings.map(warning => (
                        <p key={warning}>{warning}</p>
                    ))}
                </div>
            )}
        </div>
    );
}

export default ProjectSourceInput;
