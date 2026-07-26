from django.shortcuts import render


def privacy_policy_request(request):
    return render(request, 'privacy_policy.html')


def account_deletion_request(request):
    return render(request, 'account_deletion.html')


def support_request(request):
    return render(request, 'support.html')