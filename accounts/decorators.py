from django.http import HttpResponse, HttpResponseForbidden
from django.shortcuts import redirect

def unauthenticated_user(view_func):
	def wrapper_func(request, *args, **kwargs):
		if request.user.is_authenticated:
			return redirect('home')
		else:
			return view_func(request, *args, **kwargs)

	return wrapper_func

def allowed_users(allowed_roles=[]):
	def decorator(view_func):
		def wrapper_func(request, *args, **kwargs):

			group = None
			if request.user.groups.exists():
				group = request.user.groups.all()[0].name

			if group in allowed_roles:
				return view_func(request, *args, **kwargs)
			else:
				return HttpResponse('You are not authorized to view this page')
		return wrapper_func
	return decorator

def admin_only(view_func):
	def wrapper_function(request, *args, **kwargs):
		if request.user.is_superuser or request.user.groups.filter(name='admin').exists():
			return view_func(request, *args, **kwargs)

		if request.user.groups.filter(name='customer').exists():
			return redirect('user-page')

		return HttpResponseForbidden('You are not authorized to view this page')

	return wrapper_function