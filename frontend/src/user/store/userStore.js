
import { create } from 'zustand';
import UserService from '../services/UserService.js';
import { AccountType } from '../entities/accountType.ts';
import { getDefaultPermissions } from '../entities/permissions.ts';

// Снимок авторизации в localStorage: после перезагрузки страницы
// пользователь не вылетает на /login, пока бэкенд недоступен или
// долго отвечает. Бэкенд всё равно остаётся единственным авторитетом —
// снимок перевалидируется при каждом полном входе в защищённую зону.
const AUTH_STORAGE_KEY = 'studportrait.auth';

const readStoredAuth = () => {
    try {
        const raw = localStorage.getItem(AUTH_STORAGE_KEY);
        if (!raw) return null;
        const parsed = JSON.parse(raw);
        return parsed && typeof parsed === 'object' ? parsed : null;
    } catch {
        return null;
    }
};

const writeStoredAuth = state => {
    try {
        localStorage.setItem(
            AUTH_STORAGE_KEY,
            JSON.stringify({
                accountType: state.accountType,
                userId: state.userId,
                participantId: state.participantId,
                permissions: state.permissions
            })
        );
    } catch {
        // localStorage может быть недоступен — состояние живёт в памяти.
    }
};

const clearStoredAuth = () => {
    try {
        localStorage.removeItem(AUTH_STORAGE_KEY);
    } catch {
        // ignore
    }
};

// Неизвестная роль не должна превращаться в администратора.
const getAccountType = accountType =>
    Object.values(AccountType).includes(accountType)
        ? accountType
        : AccountType.STUDENT;

// Безопасное состояние: все разрешения выключены.
const getDeniedPermissions = () =>
    Object.fromEntries(
        Object.keys(getDefaultPermissions(AccountType.STUDENT)).map(
            permission => [permission, false]
        )
    );

const initialStoredAuth = readStoredAuth();

export const useUserStore = create((set, get) => ({
    accountType: initialStoredAuth?.accountType ?? AccountType.STUDENT,
    userId: initialStoredAuth?.userId ?? null,
    participantId: initialStoredAuth?.participantId ?? null,
    isAuthenticated: Boolean(initialStoredAuth),
    permissions: initialStoredAuth?.permissions ?? getDeniedPermissions(),
    accessStatus: initialStoredAuth ? 'ready' : 'idle',

    resetAuth: () => {
        clearStoredAuth();
        set({
            accountType: AccountType.STUDENT,
            userId: null,
            participantId: null,
            isAuthenticated: false,
            permissions: getDeniedPermissions(),
            accessStatus: 'ready'
        });
    },

    loadPermissions: async (force = false) => {
        const currentStatus = get().accessStatus;

        if (
            !force &&
            (currentStatus === 'loading' || currentStatus === 'ready')
        ) {
            return;
        }

        set({ accessStatus: 'loading' });

        try {
            const response = await UserService.getPermissions();
            const isAuthenticated = response.is_authenticated === true;

            // Если backend не подтвердил авторизацию,
            // не выдаём пользователю никаких разрешений.
            if (!isAuthenticated) {
                clearStoredAuth();
                set({
                    accountType: AccountType.STUDENT,
                    userId: null,
                    participantId: null,
                    isAuthenticated: false,
                    permissions: getDeniedPermissions(),
                    accessStatus: 'ready'
                });
                return;
            }

            const accountType = getAccountType(response.account_type);

            set({
                accountType,
                userId: response.user_id ?? null,
                participantId: response.participant_id ?? null,
                isAuthenticated: true,
                permissions: {
                    ...getDeniedPermissions(),
                    ...(response.permissions || {})
                },
                accessStatus: 'ready'
            });
            writeStoredAuth(get());
        } catch (error) {
            // Сеть/сервер недоступны (нет HTTP-статуса) — не сбрасываем
            // сохранённый вход, иначе пользователя будет постоянно
            // выбрасывать на страницу входа при каждом сбое бэкенда.
            if (!error?.status && get().isAuthenticated) {
                set({ accessStatus: 'ready' });
                return;
            }

            clearStoredAuth();
            set({
                accountType: AccountType.STUDENT,
                userId: null,
                participantId: null,
                isAuthenticated: false,
                permissions: getDeniedPermissions(),
                accessStatus: 'ready'
            });
        }
    }
}));
