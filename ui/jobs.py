"""Painel de tarefas por conta: progresso, cancelamento, retomada e limpeza."""

import streamlit as st

from core import jobs
from core.i18n import N_, t

STATE_LABELS = {
    "queued": N_("Na fila"),
    "running": N_("Em execução"),
    "cancel_requested": N_("Cancelamento solicitado"),
    "cancelled": N_("Cancelada"),
    "succeeded": N_("Concluída"),
    "completed_with_errors": N_("Concluída com falhas"),
    "failed": N_("Falhou"),
    "interrupted": N_("Interrompida"),
}


def _state_label(state):
    return t(STATE_LABELS.get(state, state))


def _report_section(title, entries, key):
    with st.expander(title):
        if not entries:
            st.caption(t("Nenhum item."))
            return
        for row in entries:
            st.markdown(f"**{t('Posição {index}: {label}', index=row['position'], label=row['label'])}**")
            if row["message"]:
                st.caption(t("Motivo: {message}", message=row["message"]))
            if row["receipt"]:
                st.caption(t("Recibo: {receipt}", receipt=row["receipt"]))


def render_jobs_panel():
    """Render the account's job panel without touching the player or other tabs."""
    jobs.reconcile_jobs()
    st.caption(t("Arquivos temporários são removidos com a tarefa; a mídia importada permanece."))
    if st.button(t("Atualizar painel"), key="jobs_refresh"):
        st.rerun()

    all_jobs = jobs.list_jobs()
    if not all_jobs:
        st.info(t("Nenhuma tarefa nesta conta."))
        return

    for job in all_jobs:
        progress = job.get("progress") or {}
        total = int(progress.get("total") or len(job.get("items", [])))
        done = int(progress.get("done") or 0)
        failed = int(progress.get("failed") or 0)
        skipped = int(progress.get("skipped") or 0)
        label = _state_label(job.get("state", ""))
        with st.expander(f"{job.get('title', '')} — {label}", expanded=False):
            st.write(t("Estado: {state}", state=label))
            st.progress(done / total if total else 0.0)
            st.write(t("Progresso: {done}/{total}", done=done, total=total))
            columns = st.columns(2)
            columns[0].write(t("Falhas: {count}", count=failed))
            columns[1].write(t("Ignorados: {count}", count=skipped))
            if job.get("error"):
                st.error(job["error"])

            job_id = job["id"]
            active = job.get("state") in ("queued", "running", "cancel_requested")
            has_retries = any(
                item.get("state") in ("failed", "unavailable", "running")
                for item in job.get("items", [])
            )
            actions = st.columns(3)
            if active and actions[0].button(t("Cancelar tarefa"), key=f"jobs_cancel_{job_id}"):
                try:
                    jobs.cancel_job(job_id)
                    st.rerun()
                except jobs.JobError as error:
                    st.error(str(error))
            if not active and has_retries and actions[1].button(
                t("Retomar itens falhos"), key=f"jobs_retry_{job_id}"
            ):
                try:
                    jobs.retry_job(job_id)
                    st.rerun()
                except jobs.JobError as error:
                    st.error(str(error))
            if not active and actions[2].button(t("Remover tarefa"), key=f"jobs_delete_{job_id}"):
                try:
                    jobs.delete_job(job_id)
                    st.rerun()
                except jobs.JobError as error:
                    st.error(str(error))

            report = jobs.job_report(job_id)
            _report_section(t("Itens concluídos"), report["done"], f"done_{job_id}")
            _report_section(t("Itens falhos"), report["failed"], f"failed_{job_id}")
            _report_section(t("Itens ignorados"), report["skipped"], f"skipped_{job_id}")
            _report_section(t("Itens pendentes"), report["pending"], f"pending_{job_id}")
