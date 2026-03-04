// frontend/src/services/api/knowledge.js
import { api } from './client';

export const getKnowledgeStatus = async () => {
  const { data } = await api.get('/v1/knowledge/status');
  return data;
};

export const uploadDocuments = async (uris) => {
  const formData = new FormData();

  for (const uri of uris) {
    const filename = uri.split('/').pop();
    formData.append('files', {
      uri,
      name: filename,
      type: 'application/pdf',
    });
  }

  const { data } = await api.post('/v1/knowledge/upload', formData, {
    headers: {
      'Content-Type': 'multipart/form-data',
    },
  });

  return data;
};

export default { getKnowledgeStatus, uploadDocuments };
