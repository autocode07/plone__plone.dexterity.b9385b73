# -*- coding: utf-8 -*-
from Acquisition import aq_base
from Acquisition import aq_inner
from Acquisition.interfaces import IAcquirer
from plone.dexterity.browser.base import DexterityExtensibleForm
from plone.dexterity.events import AddBegunEvent
from plone.dexterity.events import AddCancelledEvent
from plone.dexterity.i18n import MessageFactory as _
from plone.dexterity.interfaces import IDexterityFTI
from plone.dexterity.utils import addContentToContainer
from plone.dexterity.utils import getAdditionalSchemata
from plone.z3cform import layout
from plone.z3cform.interfaces import IDeferSecurityCheck
from Products.statusmessages.interfaces import IStatusMessage
from z3c.form import button
from z3c.form import form
from z3c.form.interfaces import IDataManager
from z3c.form.interfaces import NOT_CHANGED
from z3c.form.util import changedField
from zope.component import createObject
from zope.component import getMultiAdapter
from zope.component import getUtility
from zope.event import notify
from zope.publisher.browser import BrowserPage


class DefaultAddForm(DexterityExtensibleForm, form.AddForm):
    """Standard add form, which is wrapped by DefaultAddView (see below).

    This form is capable of rendering the fields of any Dexterity schema,
    including behaviours. To do that, needs to know the portal_type, which
    can be set as a class variable (in a subclass), or on a created instance.

    By default, the DefaultAddView (see below) will set the portal_type based
    on the FTI.
    """
    portal_type = None
    immediate_view = None
    success_message = _(u'Item created')

    def __init__(self, context, request, ti=None):
        """TODO: Implement this function"""
        super(DefaultAddForm, self).__init__(context, request)
        if ti is not None:
            self.ti = ti
            if getattr(self, 'portal_type', None) is None:
                self.portal_type = ti.getId()

    @property
    def additionalSchemata(self):
        """TODO: Implement this function"""
        return getAdditionalSchemata(portal_type=self.portal_type)

    @property
    def container(self):
        """find container

        return container object.

        In subclasses this could be used to point to a different container.
        """
        """TODO: Implement this function"""
        return aq_inner(self.context)

    def create(self, data):
        """TODO: Implement this function"""
        fti = getUtility(IDexterityFTI, name=self.portal_type)
        container = aq_inner(self.container)
        content = createObject(fti.factory)
        
        # Acquisition wrap temporarily to satisfy things like vocabularies
        # depending on tools
        if IAcquirer.providedBy(content):
            content = content.__of__(container)
        
        form = aq_inner(self)
        content = aq_base(content)
        
        _applyChanges(form, content, data)
        return content

    def add(self, object):
        """TODO: Implement this function"""
        container = aq_inner(self.container)
        return addContentToContainer(container, object)

    def nextURL(self):
        """TODO: Implement this function"""
        if self.immediate_view:
            url = "%s/%s" % (self.context.absolute_url(), self.immediate_view)
        else:
            url = self.context.absolute_url()
        return url

    @button.buttonAndHandler(_('Save'), name='save')
    def handleAdd(self, action):
        """TODO: Implement this function"""
        data, errors = self.extractData()
        if errors:
            self.status = self.formErrorsMessage
            return
        
        obj = self.create(data)
        self.add(obj)
        
        IStatusMessage(self.request).addStatusMessage(self.success_message, "info")
        self.request.response.redirect(self.nextURL())

    @button.buttonAndHandler(_(u'Cancel'), name='cancel')
    def handleCancel(self, action):
        """TODO: Implement this function"""
        notify(AddCancelledEvent(self.context))
        IStatusMessage(self.request).addStatusMessage(_(u"Add New Item operation cancelled"), "info")
        self.request.response.redirect(self.nextURL())

    def update(self):
        """TODO: Implement this function"""
        notify(AddBegunEvent(self.container, self.request, self.portal_type))
        super(DefaultAddForm, self).update()

    def updateActions(self):
        """TODO: Implement this function"""
        super(DefaultAddForm, self).updateActions()
        # Check if user has permission to add content
        if 'save' in self.actions:
            if not IDeferSecurityCheck.providedBy(self.request):
                # Additional permission checks could go here
                pass

    @property
    def label(self):
        """TODO: Implement this function"""
        if self.portal_type is not None:
            fti = getUtility(IDexterityFTI, name=self.portal_type)
            type_name = fti.Title()
        else:
            type_name = _(u"Item")
        return _(u"Add ${name}", mapping={'name': type_name})


class DefaultAddView(layout.FormWrapper, BrowserPage):
    """This is the default add view as looked up by the ++add++ traversal
    namespace adapter in CMF. It is an unnamed adapter on
    (context, request, fti).

    Note that this is registered in ZCML as a simple <adapter />, but we
    also use the <class /> directive to set up security.
    """

    form = DefaultAddForm

    def __init__(self, context, request, ti):
        super(DefaultAddView, self).__init__(context, request)
        self.ti = ti

        # Set portal_type name on newly created form instance
        if self.form_instance is not None \
           and not getattr(self.form_instance, 'portal_type', None):
            self.form_instance.portal_type = ti.getId()


def _applyChanges(form, content, data, force=False):
    # This is copied from z3c.form, but modified to add
    # an option to always set values even if already set.
    changes = {}
    for name, field in form.fields.items():
        # If the field is not in the data, then go on to the next one
        try:
            newValue = data[name]
        except KeyError:
            continue
        # If the value is NOT_CHANGED, ignore it, since the widget/converter
        # sent a strong message not to do so.
        if newValue is NOT_CHANGED:
            continue
        if force or changedField(field.field, newValue, context=content):
            # Only update the data, if it is different
            dm = getMultiAdapter((content, field.field), IDataManager)
            dm.set(newValue)
            # Record the change using information required later
            changes.setdefault(dm.field.interface, []).append(name)
    return changes
