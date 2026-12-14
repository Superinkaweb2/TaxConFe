export type SourceHierarchyLevel = 1 | 2 | 3 | 4 | 5;

export interface DocumentListItemDto {
  id: string;
  source_name: string;
  norm_number: string;
  title: string;
  hierarchy_level: SourceHierarchyLevel;
  is_citable: boolean;
  effective_from: string | null;
  source_url: string | null;
  created_at: string | null;
}

export interface DocumentUploadResponseDto {
  document_id: string;
  norm_number: string;
  title: string;
  source_name: string;
  hierarchy_level: SourceHierarchyLevel;
  effective_from: string | null;
  chunks_indexed: number;
  auto_classified: boolean;
}

export interface SourceSyncSummaryDto {
  source_name: string;
  discovered: number;
  ingested: number;
  skipped_duplicates: number;
  chunks_indexed: number;
  errors: string[];
}

export interface OfficialSyncReportDto {
  total_ingested: number;
  total_chunks_indexed: number;
  sources: SourceSyncSummaryDto[];
}

export interface NormativeChunkDto {
  chunk_id: string | null;
  document_id: string;
  chunk_index: number;
  article_ref: string | null;
  content: string;
  source_name: string;
  source_url: string | null;
  norm_number: string;
  effective_from: string | null;
  effective_to: string | null;
  hierarchy_level: SourceHierarchyLevel;
  is_citable: boolean;
}

export interface ConsultationRequestDto {
  question: string;
  reference_date?: string;
  top_k?: number;
}

export interface ConsultationResponseDto {
  consultation_id: string;
  answer: string;
  adapter_version: string;
  retrieved_chunks: NormativeChunkDto[];
  insufficient_evidence: boolean;
}

export interface CurationRecordDto {
  record_id: string;
  status: string;
  question: string;
  model_response: string;
  curated_response: string | null;
  verified_legal_basis: string[];
  reviewer_user_id?: string | null;
}

export interface CurationSubmissionDto {
  consultation_id: string;
  action: "approve" | "edit" | "reject";
  curated_response?: string;
  verified_legal_basis: string[];
  reviewer_user_id: string;
  reviewer_role?: "superadmin" | "supervisor" | "ingesta" | "contador";
}

export interface ExportDatasetResponseDto {
  batch_version: string;
  dataset_path: string;
}
