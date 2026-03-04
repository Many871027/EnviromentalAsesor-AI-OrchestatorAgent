// frontend/src/services/api/chat.js
import { api } from './client';

export const sendMessage = async (sessionId, message, userRole = 'user') => {
  const { data } = await api.post('/v1/chat', {
    session_id: sessionId,
    message,
    user_role: userRole,
  });
  return data;
};

export default { sendMessage };
