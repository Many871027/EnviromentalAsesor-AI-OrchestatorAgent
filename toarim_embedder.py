import torch
import torch.nn as nn
import torch.nn.functional as F
from typing import List, Tuple, Optional
import numpy as np

# =======================================================================
# 1. ENRIQUECIMIENTO ESTRUCTURAL (GNN Layer para Secuencias Documentales)
# =======================================================================
class DocumentGraphEnricher(nn.Module):
    """
    Aplica una convolución de grafos (GCN) sobre los chunks de un documento,
    asumiendo una topología secuencial (cadena causal bi-direccional).
    """
    def __init__(self, input_dim: int, output_dim: int):
        super().__init__()
        self.W_gnn = nn.Linear(input_dim, output_dim, bias=False)
        self.activation = nn.ReLU()

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """
        x: Tensor de shape [batch_size, seq_len, input_dim]
        """
        batch_size, seq_len, _ = x.shape
        device = x.device
        
        # Construcción de Matriz de Adyacencia para secuencia (vecinos inmediatos)
        # A_hat = D^{-1/2} * (A + I) * D^{-1/2}
        A = torch.eye(seq_len, device=device)
        idx = torch.arange(seq_len - 1, device=device)
        A[idx, idx + 1] = 1.0 # Conexión hacia adelante
        A[idx + 1, idx] = 1.0 # Conexión hacia atrás
        
        # Normalización Espectral
        D_inv_sqrt = torch.diag(1.0 / torch.sqrt(A.sum(dim=1)))
        A_hat = D_inv_sqrt @ A @ D_inv_sqrt
        
        # Propagación: H = ReLU(A_hat * X * W)
        # x_transformed shape: [batch_size, seq_len, output_dim]
        x_transformed = self.W_gnn(x) 
        
        # Multiplicación matricial por batch (A_hat es compartida)
        h_graph = torch.einsum('ij, bjd -> bid', A_hat, x_transformed)
        return self.activation(h_graph)

# =======================================================================
# 2. COMPRESIÓN DE ESPACIO LATENTE (Low-Rank SVD Projection)
# =======================================================================
class LowRankLinear(nn.Module):
    """
    Capa lineal parametrizada a través de factores SVD para compresión.
    Reduce la complejidad de O(d^2) a O(k^2).
    """
    def __init__(self, in_features: int, out_features: int, rank: int):
        super().__init__()
        # En lugar de W (out x in), usamos U (out x rank) y V (rank x in)
        self.U = nn.Parameter(torch.randn(out_features, rank) / np.sqrt(rank))
        self.V = nn.Parameter(torch.randn(rank, in_features) / np.sqrt(in_features))
        self.bias = nn.Parameter(torch.zeros(out_features))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        # W = U @ V
        W_approx = self.U @ self.V
        return F.linear(x, W_approx, self.bias)

# =======================================================================
# 3. BUCLE INTERNO HOPE (Titan Memory con Sherman-Morrison)
# =======================================================================
class TitanMemoryLayer(nn.Module):
    """
    Núcleo del algoritmo HOPE. Implementa el aprendizaje anidado (Nested Learning)
    con inversión de matrices estable mediante el Lema de Sherman-Morrison.
    """
    def __init__(self, dim: int, latent_k: int):
        super().__init__()
        self.latent_k = latent_k
        
        # Proyecciones comprimidas
        self.proj_q = LowRankLinear(dim, latent_k, rank=latent_k // 2)
        self.proj_k = LowRankLinear(dim, latent_k, rank=latent_k // 2)
        self.proj_v = LowRankLinear(dim, latent_k, rank=latent_k // 2)
        
        # Redes de compuertas (Dinámica de Hiperparámetros)
        self.gate_eta = nn.Sequential(nn.Linear(dim, 1), nn.Sigmoid())
        self.gate_alpha = nn.Sequential(nn.Linear(dim, 1), nn.Sigmoid())
        
        # Proyección de salida
        self.proj_out = nn.Linear(latent_k, dim)

    def forward(self, x: torch.Tensor, initial_state: Optional[torch.Tensor] = None) -> Tuple[torch.Tensor, torch.Tensor]:
        batch_size, seq_len, _ = x.shape
        device = x.device
        
        # Inicialización del estado de memoria M
        if initial_state is not None:
            M = initial_state
        else:
            M = torch.zeros((batch_size, self.latent_k, self.latent_k), device=device)
            
        outputs = []
        
        for t in range(seq_len):
            x_t = x[:, t, :] # [batch_size, dim]
            
            # Generación de variables latentes
            q_t = self.proj_q(x_t) # [batch_size, latent_k]
            k_t = self.proj_k(x_t)
            v_t = self.proj_v(x_t)
            
            # Tasas de aprendizaje dinámicas
            eta_t = self.gate_eta(x_t)   # [batch_size, 1]
            alpha_t = self.gate_alpha(x_t) # [batch_size, 1]
            
            # INFERENCIA: y_t = M_{t-1} * q_t
            y_t = torch.bmm(M, q_t.unsqueeze(2)).squeeze(2)
            
            # SORPRESA (Error): e_t = v_t - M_{t-1} * k_t
            m_k = torch.bmm(M, k_t.unsqueeze(2)).squeeze(2)
            e_t = v_t - m_k
            
            # ACTUALIZACIÓN ESTABLE (Sherman-Morrison Lema)
            # Denominador = 1 + eta_t * ||k_t||^2  (Regularización implícita)
            k_norm_sq = torch.sum(k_t ** 2, dim=1, keepdim=True)
            denom = 1.0 + (eta_t * k_norm_sq)
            
            # Factor de actualización
            update_factor = (eta_t / denom).unsqueeze(2) # [batch_size, 1, 1]
            
            # Producto externo: e_t (x) k_t^T
            outer_prod = torch.bmm(e_t.unsqueeze(2), k_t.unsqueeze(1)) # [b, k, k]
            
            # Evolución de M
            M = (alpha_t.unsqueeze(2) * M) + (update_factor * outer_prod)
            
            outputs.append(y_t)
            
        # Apilar y proyectar a dimensión original
        Y = torch.stack(outputs, dim=1) # [batch_size, seq_len, latent_k]
        return self.proj_out(Y), M

# =======================================================================
# 4. MODELO COMPLETO TÓARIM (Graph + Titan + Pooling)
# =======================================================================
class TóarimEmbeddingModel(nn.Module):
    def __init__(self, vocab_size: int, embed_dim: int, latent_k: int):
        super().__init__()
        self.token_embedding = nn.Embedding(vocab_size, embed_dim)
        
        # Pipeline Algorítmico
        self.gnn_enricher = DocumentGraphEnricher(embed_dim, embed_dim)
        self.titan_memory = TitanMemoryLayer(embed_dim, latent_k)
        self.layer_norm = nn.LayerNorm(embed_dim)

    def forward(self, input_ids: torch.Tensor, initial_state: Optional[torch.Tensor] = None) -> Tuple[torch.Tensor, torch.Tensor]:
        """
        Produce el vector embebido final con normalización esférica, 
        y retorna la matriz Titan Memory `M` de estado final.
        """
        # 1. Base Embeddings
        x = self.token_embedding(input_ids)
        
        # 2. Enriquecimiento Estructural
        x_graph = self.gnn_enricher(x)
        
        # 3. Aprendizaje Anidado (Recibe e inyecta la memoria persistente)
        x_titan, M_final = self.titan_memory(x_graph, initial_state)
        x_norm = self.layer_norm(x_titan + x) # Conexión residual
        
        # 4. Mean Pooling vectorial
        doc_embedding = torch.mean(x_norm, dim=1)
        
        # 5. Normalización L2 para similitud de coseno
        return F.normalize(doc_embedding, p=2, dim=1), M_final

# =======================================================================
# 5. API DE LIBRERÍA (Clase Wrapper para uso en Producción)
# =======================================================================
class TóarimEmbedder:
    """
    Interfaz de alto nivel para inicializar el modelo, cargar pesos 
    y ejecutar la generación de embeddings desde cualquier script.
    """
    def __init__(self, vocab_size: int = 30522, embed_dim: int = 768, latent_k: int = 128, model_path: Optional[str] = None, compile_model: bool = False, device: str = None):
        if device is None:
            self.device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
        else:
            self.device = torch.device(device)
            
        self.model = TóarimEmbeddingModel(vocab_size, embed_dim, latent_k).to(self.device)
        if model_path:
            self.model.load_state_dict(torch.load(model_path, map_location=self.device))
        
        self.model.eval()
        
        if compile_model:
            print(f"[Tóarim] Applying torch.compile optimizations for device {self.device}...")
            # Forzamos compatibilidad con CPU sin Triton si es necesario
            self.model = torch.compile(self.model) # Modo inferencia estricto (Bucle externo desactivado)

    @torch.no_grad()
    def encode(self, tokenized_chunks: List[List[int]], maintain_state: bool = False) -> np.ndarray:
        """
        Genera el vector embebido a partir de chunks tokenizados.
        Si maintain_state=True, procesa los chunks secuencialmente inyectando 
        el estado de memoria M del chunk anterior al siguiente (Nested Learning continuo).
        """
        device_type = 'cuda' if self.device.type == 'cuda' else 'cpu'
        
        with torch.autocast(device_type=device_type, dtype=torch.bfloat16):
            if maintain_state:
                # Procesamiento secuencial puro
                embeddings = []
                M_state = None
                
                for chunk in tokenized_chunks:
                    input_tensor = torch.tensor([chunk], dtype=torch.long, device=self.device)
                    emb, M_state = self.model(input_tensor, initial_state=M_state)
                    embeddings.append(emb)
                    
                embeddings = torch.cat(embeddings, dim=0)
                # Convertir a float32 antes de mandar a Numpy (Numpy no soporta natively bfloat16 de PyTorch)
                return embeddings.float().cpu().numpy()
                
            else:
                # Procesamiento aislado/paralelo original
                max_len = max(len(chunk) for chunk in tokenized_chunks)
                padded_inputs = [chunk + [0]*(max_len - len(chunk)) for chunk in tokenized_chunks]
                
                input_tensor = torch.tensor(padded_inputs, dtype=torch.long, device=self.device)
                embeddings, _ = self.model(input_tensor)
                
                return embeddings.float().cpu().numpy()

    # ===================================================================
    # LangChain Embeddings Interface (Required by Chroma / LangChain)
    # ===================================================================

    def _tokenize_text(self, text: str, max_tokens: int = 512) -> List[int]:
        """Simple hash-based tokenizer for text -> token_ids conversion.
        Maps each whitespace-separated word to a vocab index via hashing."""
        words = text.lower().split()
        token_ids = [hash(w) % (self.model.token_embedding.num_embeddings - 1) + 1 for w in words]
        return token_ids[:max_tokens] if len(token_ids) > max_tokens else token_ids

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        """LangChain-compatible: Embed a list of document strings."""
        if not texts:
            return []
        tokenized = [self._tokenize_text(t) for t in texts]
        # Filter out empty tokenizations
        tokenized = [t if t else [0] for t in tokenized]
        embeddings = self.encode(tokenized, maintain_state=False)
        return embeddings.tolist()

    def embed_query(self, text: str) -> List[float]:
        """LangChain-compatible: Embed a single query string."""
        tokenized = self._tokenize_text(text)
        if not tokenized:
            tokenized = [0]
        embedding = self.encode([tokenized], maintain_state=False)
        return embedding[0].tolist()