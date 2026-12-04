import React from 'react';
import { act, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ToastContainer } from 'react-toastify';
import BaseService from './BaseService';

describe('BaseService notifications', () => {
    beforeEach(() => {
        vi.spyOn(console, 'error').mockImplementation(() => {});
        render(<ToastContainer autoClose={false} />);
    });

    afterEach(() => vi.restoreAllMocks());

    it('shows one translated notification for concurrent failures and a retry across services', async () => {
        const services = [new BaseService(), new BaseService()];
        const fail = () => Promise.reject(new TypeError('Failed to fetch'));
        let results;

        await act(async () => {
            results = await Promise.allSettled(
                Array.from({ length: 10 }, (_, index) => services[index % services.length].request(fail, `Ошибка запроса ${index}`))
            );
        });
        await act(async () => {
            await services[0].request(fail).catch(() => {});
        });

        expect(screen.getAllByRole('alert')).toHaveLength(1);
        expect(screen.getByRole('alert')).toHaveTextContent('Не удалось загрузить данные');
        expect(results.every(result => result.status === 'rejected' && result.reason.message === 'Не удалось загрузить данные')).toBe(true);
    });

    it.each(['NetworkError when attempting to fetch resource.', 'Load failed'])('translates the browser error: %s', async message => {
        await act(async () => {
            await expect(new BaseService().request(() => Promise.reject(new TypeError(message)))).rejects.toThrow(
                'Не удалось загрузить данные'
            );
        });
        expect(screen.getByRole('alert')).toHaveTextContent('Не удалось загрузить данные');
    });

    it('preserves a specific server error', async () => {
        await act(async () => {
            await expect(
                new BaseService().request(async () => ({ json: async () => ({ ok: false, message: 'Недостаточно прав' }) }))
            ).rejects.toThrow('Недостаточно прав');
        });
        expect(screen.getByRole('alert')).toHaveTextContent('Недостаточно прав');
    });
});
