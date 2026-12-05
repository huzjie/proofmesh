{{/*
Standard two-name helper pair.  Kept minimal on purpose: a chart for a
single-container service does not need the full set of name/label/serviceaccount
helpers that a scaffold generates, and every unused helper is a line somebody
eventually misreads.
*/}}
{{- define "proofmesh.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" -}}
{{- end -}}

{{- define "proofmesh.fullname" -}}
{{- printf "%s-%s" .Release.Name (include "proofmesh.name" .) | trunc 63 | trimSuffix "-" -}}
{{- end -}}
