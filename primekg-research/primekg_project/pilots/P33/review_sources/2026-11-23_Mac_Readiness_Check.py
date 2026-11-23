#!/usr/bin/env python3
"""Read-only environment check for the PrimeKG research project.

Run in Terminal from the folder containing this file:
    python3 Mac_Readiness_Check.py

Prints processor, memory, OS, Python/package versions and small PyTorch operation
checks. It does not install software, read study data, inspect user files, report
serial numbers, or contact a network. Operation checks are compatibility checks,
not a benchmark or a biological experiment. Run this with the same Python
interpreter that will run the research code.
"""
import importlib.metadata
import importlib.util
import json
import os
import platform
import subprocess


def sysctl(key):
    try:
        r = subprocess.run(['/usr/sbin/sysctl', '-n', key], capture_output=True,
                           text=True, check=False, timeout=5)
        return r.stdout.strip() if r.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired):
        return None


def package_version(name):
    try:
        return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        return None


def main():
    is_mac = platform.system() == 'Darwin'
    report = {
        'purpose': 'Hardware and software compatibility check; no study run',
        'is_mac': is_mac,
        'operating_system': platform.system(),
        'os_version': platform.mac_ver()[0] if is_mac else platform.release(),
        'python_version': platform.python_version(),
        'python_architecture': platform.machine(),
        'logical_cpus_visible_to_python': os.cpu_count(),
        'packages': {p: package_version(p) for p in ('numpy', 'scipy', 'pandas', 'torch')},
    }
    if is_mac:
        mem = sysctl('hw.memsize')
        report.update({
            'hardware_model': sysctl('hw.model'),
            'chip_or_processor': sysctl('machdep.cpu.brand_string'),
            'physical_cpu_cores': sysctl('hw.physicalcpu'),
            'memory_gib': round(int(mem) / 2**30, 1) if mem and mem.isdigit() else None,
            'python_running_under_rosetta': sysctl('sysctl.proc_translated') == '1',
        })
    else:
        report['note'] = 'This is not a Mac. These findings describe only this computer.'
    if importlib.util.find_spec('torch') is None:
        report['torch_checks'] = 'Skipped: PyTorch is not installed in this interpreter.'
    else:
        try:
            import torch
            torch.set_num_threads(1)
            mps_backend = getattr(torch.backends, 'mps', None)
            mps_built = bool(mps_backend and mps_backend.is_built())
            mps_available = bool(mps_backend and mps_backend.is_available())
            report.update(mps_built=mps_built, mps_available=mps_available)
            checks = {}
            for device in (['cpu', 'mps'] if mps_available else ['cpu']):
                checks[device] = {}
                try:
                    x = torch.arange(32, dtype=torch.float32, device=device).reshape(4, 8) / 32
                    w = torch.ones((8, 3), dtype=torch.float32, device=device, requires_grad=True)
                    loss = (x @ w).square().mean()
                    loss.backward()
                    if device == 'mps':
                        torch.mps.synchronize()
                    ok = bool(torch.isfinite(loss).item() and torch.isfinite(w.grad).all().item())
                    checks[device]['dense_forward_and_backward'] = 'passed' if ok else 'nonfinite'
                except Exception as exc:
                    checks[device]['dense_forward_and_backward'] = type(exc).__name__ + ': ' + str(exc).split('\n')[0][:200]
                try:
                    idx = torch.tensor([[0, 1, 2, 3], [1, 2, 3, 0]], device=device)
                    val = torch.ones(4, dtype=torch.float32, device=device)
                    adj = torch.sparse_coo_tensor(idx, val, (4, 4), device=device).coalesce()
                    h = torch.ones((4, 2), dtype=torch.float32, device=device, requires_grad=True)
                    out = torch.sparse.mm(adj, h)
                    out.sum().backward()
                    if device == 'mps':
                        torch.mps.synchronize()
                    ok = bool(torch.isfinite(out).all().item() and torch.isfinite(h.grad).all().item())
                    checks[device]['sparse_message_operation'] = 'passed' if ok else 'nonfinite'
                except Exception as exc:
                    checks[device]['sparse_message_operation'] = type(exc).__name__ + ': ' + str(exc).split('\n')[0][:200]
            report['torch_checks'] = checks
            report['interpretation'] = 'Passing these small checks does not establish that the complete MOTIF or P32 pipeline supports this device. A real-query timing and score/gradient check is still needed.'
        except Exception as exc:
            report['torch_import_or_initialization_error'] = type(exc).__name__ + ': ' + str(exc).split('\n')[0][:200]
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
