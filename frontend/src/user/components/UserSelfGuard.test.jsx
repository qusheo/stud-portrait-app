import { afterEach, describe, expect, it } from 'vitest';
import { render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import UserSelfGuard from './UserSelfGuard.jsx';
import { useUserStore } from '../store/userStore.js';

function renderAt(path, participantId = 10) {
    useUserStore.setState({ participantId });

    return render(
        <MemoryRouter initialEntries={[path]}>
            <Routes>
                <Route element={<UserSelfGuard />}>
                    <Route path="/user/:userId" element={<div>Мой профиль</div>} />
                    <Route path="/user/:userId/report/:reportType" element={<div>Мой отчёт</div>} />
                </Route>
                <Route path="/" element={<div>Главная</div>} />
            </Routes>
        </MemoryRouter>
    );
}

afterEach(() => {
    useUserStore.setState({ participantId: null });
});

describe('UserSelfGuard', () => {
    it('пускает на собственный профиль', () => {
        renderAt('/user/10');
        expect(screen.getByText('Мой профиль')).toBeInTheDocument();
    });

    it('переадресует с чужого профиля на свой', () => {
        renderAt('/user/5');
        expect(screen.getByText('Мой профиль')).toBeInTheDocument();
    });

    it('пускает на собственный отчёт', () => {
        renderAt('/user/10/report/competences');
        expect(screen.getByText('Мой отчёт')).toBeInTheDocument();
    });

    it('переадресует с чужого отчёта на свой отчёт того же типа', () => {
        renderAt('/user/5/report/competences');
        expect(screen.getByText('Мой отчёт')).toBeInTheDocument();
    });

    it('переадресует с некорректного типа отчёта на свой профиль', () => {
        renderAt('/user/10/report/unknown');
        expect(screen.getByText('Мой профиль')).toBeInTheDocument();
    });

    it('переадресует на главную, если у аккаунта нет participantId', () => {
        renderAt('/user/10', null);
        expect(screen.getByText('Главная')).toBeInTheDocument();
    });
});
