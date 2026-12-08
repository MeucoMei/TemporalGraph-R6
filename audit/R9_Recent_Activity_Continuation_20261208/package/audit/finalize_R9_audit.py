import csv,json,sys,hashlib
from pathlib import Path
root=Path(sys.argv[1]); pkg=root/'R9_Independent_Time_Diagnostic'; results=pkg/'results'
report=root/'R9_Completion_Report_CN.md'; body=report.read_text(encoding='utf-8')
if '### 冗余与查询覆盖' not in body:
    rows=list(csv.DictReader((results/'redundancy_summary.csv').open(encoding='utf-8-sig',newline='')))
    section=['### 冗余与查询覆盖','','| 数据集 | 训练正例 30 日计数等于累计数 | 验证正例 30 日计数等于累计数 | 均匀负例同计数比例 | 精确累计数负例查询覆盖 | 同计数对中近期计数不同 | 精确同数候选对均值 |','|---|---:|---:|---:|---:|---:|---:|']
    for r in rows:
        section.append('| '+r['dataset']+' | '+f"{float(r['train_30d_eq_total']):.6f}"+' | '+f"{float(r['validation_30d_eq_total']):.6f}"+' | '+f"{float(r['uniform_negative_30d_eq_total']):.6f}"+' | '+f"{float(r['exact_count_query_coverage']):.6f}"+' | '+f"{float(r['recent_diff_given_exact_count']):.6f}"+' | '+f"{float(r['exact_count_pairs_mean']):.3f}"+' |')
    section += ['', '这些比例描述累计计数与近期活动的冗余及验证查询可比性，不是独立信息或因果效应估计。','']
    marker='## 条件性 R9-D：CPU 技术准入失败'
    body=body.replace(marker,'\n'.join(section)+marker)
    report.write_text(body,encoding='utf-8')
parity=json.loads(next((root/'R9D_results').rglob('cpu_parity.json')).read_text(encoding='utf-8'))
ctx={
 'task':'R9-D CPU parity admission audit',
 'r9_summary_sha256':hashlib.sha256((results/'summary.json').read_bytes()).hexdigest(),
 'original_r9_gates':{'Wikipedia_CT-C':True,'LastFM_CT-C':True,'Reddit_CT-C':False},
 'cpu_guard':{'runtime':'PyTorch 2.7.1+cu128','process_started_with_CUDA_VISIBLE_DEVICES':'-1','visible_cuda_devices':0,'TGN_device':'cpu','GPU_used':False},
 'performed':{'dataset':'Wikipedia','seed':0,'frozen_rank_replay_seconds':parity['seconds'],'readout_fit_started':False,'other_seeds_run':False,'LastFM_R9D_started':False,'test_scores_read':False},
 'parity_thresholds':{'exact_rank_fraction_min':0.999,'mrr_absolute_error_max':0.0001},
 'observed':{'exact_rank_fraction':parity['exact_rank_fraction'],'mrr_absolute_error':parity['mrr_absolute_error'],'old_lock_sha256':parity['old_lock_sha256'],'checkpoint_sha256':parity['checkpoint_sha256'],'original_validation_rank_sha256':parity['original_validation_rank_sha256']},
 'status':'TECHNICAL_STOP',
 'stop_reason':'Exact rank agreement failed the frozen >=0.999 threshold for both pools. MRR error passed but cannot substitute. No threshold or source change, and no retry/other seed.'
}
(root/'R9D_technical_stop.json').write_text(json.dumps(ctx,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
transfer={
 'LastFM_input_transfer':{'source_host':'book@10.2.15.137','source_root':'/home/book/temporalgraph-r6-20261206/p0p1-research/protocol/r6_candidates/LastFM','files':['all_positive_events.npz','validation_candidates.npz'],'sha256':[ 'ae7ed620795d178941a0dba8e638ce77b132551ddeed0aaca8e5255b39f48318','196a0076709289cacd2238109d4348463b61ac64aa319d126daca916bd16cf96'],'source_unchanged':True},
 'R9D_old_run_copy':{'method':'read-only scp into new R9D_INPUTS folder','copied_files':45,'copied_bytes':326154706,'contents_used_for_replay':['fixed_50pct/seed0/best.pt','fixed_50pct/seed0/fit_receipt.json','fixed_50pct/seed0/validation_ranks.npz','dataset validation lock','Wikipedia frozen gate receipt'],'test_rank_files_present_in_temporary_copy':True,'test_rank_contents_opened_or_hashed':False,'test_rank_files_used_by_readout':False,'not_uploaded_to_github':True},
 'technical_environment':{'server':'CentOS Linux 7','server_python':'3.7.1','server_dns_to_pypi_and_github':'failed','R9_CPU_execution':'isolated Windows Python 3.12.10 per pinned requirements','R9D_CPU_execution':'PyTorch with zero visible CUDA devices'}
}
(root/'R9_transfer_audit.json').write_text(json.dumps(transfer,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print('Updated completion report redundancy section; wrote R9-D technical stop and transfer audit.')
