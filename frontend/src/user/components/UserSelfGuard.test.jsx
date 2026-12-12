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
                <Route
                    path="/user/:userId"
                    element={<div>Публичный профиль</div>}
                />

                <Route element={<UserSelfGuard />}>
                    <Route
                        path="/user/:userId/report/:reportType"
                        element={<div>Мой отчёт</div>}
                    />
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
    it('разрешает открывать собственный профиль', () => {
        renderAt('/user/10');
        expect(screen.getByText('Публичный профиль')).toBeInTheDocument();
    });

    it('разрешает открывать чужой публичный профиль', () => {
        renderAt('/user/5');
        expect(screen.getByText('Публичный профиль')).toBeInTheDocument();
    });

    it('пускает на собственный отчёт', () => {
        renderAt('/user/10/report/competences');
        expect(screen.getByText('Мой отчёт')).toBeInTheDocument();
    });

    it('перенаправляет с чужого отчёта на собственный отчёт того же типа', () => {
        renderAt('/user/5/report/competences');
        expect(screen.getByText('Мой отчёт')).toBeInTheDocument();
    });

    it('перенаправляет с некорректного типа отчёта на собственный профиль', () => {
        renderAt('/user/10/report/unknown');
        expect(screen.getByText('Публичный профиль')).toBeInTheDocument();
    });

    it('перенаправляет на главную, если нет participantId', () => {
        renderAt('/user/10/report/competences', null);
        expect(screen.getByText('Главная')).toBeInTheDocument();
    });
});