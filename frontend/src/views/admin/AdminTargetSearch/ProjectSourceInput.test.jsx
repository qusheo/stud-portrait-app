import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ProjectService } from '@services';
import ProjectSourceInput from './ProjectSourceInput.jsx';
import ProjectFeaturePreview from './ProjectFeaturePreview.jsx';

vi.mock('@services', () => ({
    ProjectService: { analyzePassport: vi.fn(), analyzeFreeTopic: vi.fn() }
}));

function renderSource(mode) {
    const callbacks = { onAnalyze: vi.fn(), onInputChange: vi.fn() };
    const queryClient = new QueryClient();
    render(
        <QueryClientProvider client={queryClient}>
            <ProjectSourceInput
                mode={mode}
                {...callbacks}
            />
        </QueryClientProvider>
    );
    return callbacks;
}

function responseFor(input) {
    return {
        data: {
            project_input: input,
            profile: { interests: {}, activities: {}, products: {}, evidence: {} },
            requirements: { competencies: { res_comp_leadership: 'medium' } },
            warnings: []
        }
    };
}

describe('ProjectSourceInput', () => {
    beforeEach(() => {
        vi.stubGlobal(
            'ResizeObserver',
            class {
                observe() {}
                unobserve() {}
                disconnect() {}
            }
        );
    });

    afterEach(() => vi.unstubAllGlobals());

    it('passes extracted fields into the search and accepts corrections', async () => {
        const input = { source_kind: 'university_passport', title: 'Помощь приюту', goal: 'Подготовить буклет' };
        const response = responseFor(input);
        ProjectService.analyzePassport.mockResolvedValueOnce(response);
        const { onAnalyze, onInputChange } = renderSource('university_passport');
        const file = new File(['passport'], 'passport.docx');

        fireEvent.change(screen.getByLabelText(/паспорт проекта/i), { target: { files: [file] } });
        fireEvent.click(screen.getByRole('button', { name: 'Прочитать паспорт' }));

        await waitFor(() => expect(onAnalyze).toHaveBeenCalledWith(response.data));
        expect(ProjectService.analyzePassport).toHaveBeenCalledWith(file);
        fireEvent.change(screen.getByLabelText('Цель проекта'), { target: { value: 'Снять видеоролик' } });
        expect(onInputChange).toHaveBeenLastCalledWith({ ...input, goal: 'Снять видеоролик' });

        fireEvent.change(screen.getByLabelText(/паспорт проекта/i), { target: { files: [] } });
        expect(onInputChange).toHaveBeenLastCalledWith(null);
        expect(screen.queryByLabelText('Цель проекта')).toBeNull();
    });

    it('submits free text without a catalogue project', async () => {
        const input = {
            source_kind: 'free_topic',
            title: 'Доступная городская среда',
            description: 'Создать видеоролик об экологии',
            desired_product: 'Информационный фильм'
        };
        ProjectService.analyzeFreeTopic.mockResolvedValueOnce(responseFor(input));
        const { onAnalyze, onInputChange } = renderSource('free_topic');

        const button = screen.getByRole('button', { name: 'Проанализировать тему' });
        expect(button).toBeDisabled();
        fireEvent.change(screen.getByLabelText('Название проекта'), { target: { value: input.title } });
        expect(button).toBeDisabled();
        expect(screen.getByLabelText('Название проекта')).toBeRequired();
        expect(screen.getByLabelText('Описание проекта')).toBeRequired();
        expect(screen.getByLabelText('Ожидаемый результат')).toBeRequired();
        fireEvent.change(screen.getByLabelText('Описание проекта'), { target: { value: input.description } });
        fireEvent.change(screen.getByLabelText('Ожидаемый результат'), { target: { value: '   ' } });
        expect(button).toBeDisabled();
        fireEvent.change(screen.getByLabelText('Ожидаемый результат'), { target: { value: input.desired_product } });
        fireEvent.click(button);

        await waitFor(() => expect(onAnalyze).toHaveBeenCalled());
        expect(ProjectService.analyzeFreeTopic).toHaveBeenCalledWith(input);
        expect(screen.getByRole('region', { name: 'Предварительный просмотр признаков проекта' })).toBeVisible();
        fireEvent.change(screen.getByLabelText('Описание проекта'), { target: { value: 'Другая задача' } });
        expect(screen.queryByRole('region')).toBeNull();
        expect(onInputChange).toHaveBeenLastCalledWith(null);
    });

    it('shows classifier evidence and explicit missing features for both sources', () => {
        const profile = {
            interests: { nature_protection: 0.8 },
            activities: { video_production: 0.8 },
            products: { video_production: 0.8 },
            evidence: {
                'interest:nature_protection': [{ source: 'description', phrase: 'экология' }],
                'interest:photo_video': [{ source: 'activity:video_production', phrase: 'video_production' }],
                'activity:video_production': [{ source: 'tasks', phrase: 'создать видеоролик' }],
                'product:video_production': [{ source: 'desired_product', phrase: 'информационный фильм' }]
            }
        };
        const { rerender } = render(<ProjectFeaturePreview profile={profile} />);
        expect(screen.getByText('Экология и природа')).toBeVisible();
        expect(screen.getByText('информационный фильм', { exact: true })).toBeVisible();
        expect(screen.queryByText(/video_production/)).toBeNull();
        rerender(<ProjectFeaturePreview profile={{ interests: {}, activities: {}, products: {} }} />);
        expect(screen.getAllByText('Не определено')).toHaveLength(4);
    });
});
