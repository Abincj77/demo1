from .views import *
from customer.models import *




class InterviewScheduleListTest(generics.ListAPIView):
    permission_classes = [IsEmployer]
    serializer_class = InterviewScheduleSerializer
    queryset = InterviewSchedule.objects.select_related("user","job").order_by("-interview_date")

    def post(self,request, *args, **kwargs):
        try:
            interview_type = self.request.data.get("interview_type")
            from_date = self.request.data.get("from_date")
            to_date = self.request.data.get("to_date")
            interview_status = self.request.data.get("interview_status")

            self.queryset = self.queryset.filter(job__org_id__user_id=request.user)

            if interview_status:
                try:
                    interview_status = choice_label(interview_status,InterviewSchedule.INTERVIEW_STATUS)
                except Exception:
                    return Response({
                    "status": "failed",
                    "response_code": 400,
                    "error": "Invalid interview type"
                })
            
                self.queryset = self.queryset.filter(interview_status=interview_status)
            
            if interview_type:
                try:
                    interview_type = choice_label(interview_type,InterviewSchedule.INTERVIEW_TYPES)
                except Exception:
                    return Response({
                    "status": "failed",
                    "response_code": 400,
                    "error": "Invalid interview type"
                })

                self.queryset = self.queryset.filter(interview_type=interview_type)


            try:
                if from_date:
                    from_date = datetime.strptime(from_date.strip(), "%Y-%m-%d").date()
                if to_date:
                    to_date = datetime.strptime(to_date.strip(), "%Y-%m-%d").date()
            except ValueError:
                return Response({
                    "status": "failed",
                    "response_code": 400,
                    "error": "Date must be in YYYY-MM-DD format"
                })

            if from_date and to_date:
                if from_date > to_date:
                    from_date, to_date = to_date, from_date
                self.queryset = self.queryset.filter(interview_date__range=[from_date,to_date])
            elif from_date:
                self.queryset = self.queryset.filter(interview_date__gte=from_date)
            elif to_date:
                self.queryset = self.queryset.filter(interview_date__lte=to_date)
        
        
            response = super().get(request,*args,**kwargs)
            return Response({
                    "status":"success",
                    "response_code":200,
                    "message":"success",
                    "data":response.data
            })
        
        except Exception as e:
            message = str(e)
            create_log_db(request.path, message)
            return Response({
                "status": "failed",
                "response_code": status.HTTP_500_INTERNAL_SERVER_ERROR,
                "error": message
            })
       


