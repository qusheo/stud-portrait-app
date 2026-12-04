import { toast } from 'react-toastify';

const DATA_LOAD_ERROR_MESSAGE = 'Не удалось загрузить данные';
const NETWORK_ERROR_MESSAGES = ['Failed to fetch', 'NetworkError when attempting to fetch resource.', 'Load failed'];

class BaseService {
    async request(apiCall, errorMessage = DATA_LOAD_ERROR_MESSAGE) {
        try {
            const response = await apiCall();
            const data = await response.json().catch(() => null);

            if (!data || data.ok === false || data.status === 'error') {
                throw new Error(data?.message || errorMessage);
            }
            return data;
        } catch (err) {
            console.error(errorMessage, err);
            const error = NETWORK_ERROR_MESSAGES.includes(err.message) ? new Error(DATA_LOAD_ERROR_MESSAGE, { cause: err }) : err;
            const message = error.message || errorMessage;
            toast.error(message, { toastId: `request-error:${message}` });
            throw error;
        }
    }
}

export default BaseService;
