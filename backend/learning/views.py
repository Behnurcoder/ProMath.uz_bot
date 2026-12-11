from rest_framework import viewsets
from rest_framework.permissions import AllowAny
from .models import Section, Topic
from .serializers import SectionSerializer, TopicSerializer

class SectionViewSet(viewsets.ReadOnlyModelViewSet):
    queryset=Section.objects.all()
    serializer_class=SectionSerializer
    permission_classes=[AllowAny]
    authentication_classes=[]

class TopicViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class=TopicSerializer
    permission_classes=[AllowAny]
    authentication_classes=[]
    def get_queryset(self):
        qs=Topic.objects.all()
        if self.request.query_params.get("section")=="ms": qs=qs.exclude(source_id__gte=39)
        return qs
