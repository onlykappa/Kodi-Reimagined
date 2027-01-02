import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys,tempfile,unittest
from pathlib import Path
import shared_files
sys.path.insert(0,str(shared_files.LIB))
import retired_addons as r


class Rpc:
    def __init__(self,on):self.on=set(on);self.calls=[]
    def __call__(self,method,params):
        self.calls.append((method,params['addonid']))
        if method=='Addons.GetAddonDetails':return {'addon':{'enabled':params['addonid'] in self.on}}
        self.on.discard(params['addonid']);return 'OK'


class Retired(unittest.TestCase):
    def test_switches_off_only_what_is_on_and_only_once(self):
        with tempfile.TemporaryDirectory() as folder:
            rpc=Rpc({'plugin.video.the-loop','plugin.video.thecrew','plugin.video.elementum'});lines=[]
            self.assertEqual(r.disable_once(rpc,folder,lines.append),'done')
            self.assertEqual(rpc.on,{'plugin.video.elementum'})                   # nothing else is touched
            self.assertIn('switched off 2',lines[0])
            rpc2=Rpc({'plugin.video.the-loop'})                                     # a person turned it back on later
            self.assertEqual(r.disable_once(rpc2,folder,lines.append),'already done');self.assertEqual(rpc2.calls,[])
    def test_no_folder_and_a_failing_rpc_do_not_raise(self):
        self.assertEqual(r.disable_once(Rpc(()),'',print),'skipped')
        def boom(method,params):raise RuntimeError('x')
        with tempfile.TemporaryDirectory() as folder:self.assertEqual(r.disable_once(boom,folder,lambda t:None),'done')
    def test_never_lists_elementum_or_our_own_add_ons(self):
        for keep in ('elementum','bootstrap','themoviedb','watch'):self.assertFalse(any(keep in a for a in r.RETIRED))
    def test_umbrella_is_retired_with_its_repository(self):
        self.assertIn('plugin.video.umbrella',r.RETIRED);self.assertIn('plugin.video.youtube',r.RETIRED);self.assertIn('plugin.video.youtube.fusion',r.RETIRED);self.assertIn('repository.umbrella',r.LEFTOVERS)

class Removed(unittest.TestCase):
    def test_removes_only_the_named_add_ons_once_and_asks_for_a_rescan(self):
        import os
        with tempfile.TemporaryDirectory() as root:
            addons=os.path.join(root,'addons');data=os.path.join(root,'data');state=os.path.join(root,'state')
            for name in ('plugin.video.the-loop','plugin.video.thecrew','repository.loop','plugin.video.umbrella','script.module.jetextractors','plugin.video.elementum'):
                os.makedirs(os.path.join(addons,name));open(os.path.join(addons,name,'addon.xml'),'w').close()
            os.makedirs(os.path.join(data,'plugin.video.the-loop'))
            rpc=Rpc(());scans=[];lines=[]
            self.assertEqual(r.remove_once(rpc,state,lines.append,addons,data,lambda:scans.append(1)),'removed')
            self.assertEqual(sorted(os.listdir(addons)),['plugin.video.elementum','script.module.jetextractors'])
            self.assertFalse(os.path.exists(os.path.join(data,'plugin.video.the-loop')))
            self.assertEqual((len(scans),'removed 4' in lines[0]),(1,True))
            self.assertEqual(r.remove_once(rpc,state,lines.append,addons,data,lambda:scans.append(1)),'already done');self.assertEqual(len(scans),1)
    def test_umbrella_goes_with_its_saved_data_and_its_tmdb_helper_players(self):
        import os
        with tempfile.TemporaryDirectory() as root:
            addons=os.path.join(root,'addons');data=os.path.join(root,'data');state=os.path.join(root,'state')
            os.makedirs(os.path.join(addons,'plugin.video.umbrella'));open(os.path.join(addons,'plugin.video.umbrella','addon.xml'),'w').close()
            os.makedirs(os.path.join(data,'plugin.video.umbrella'));open(os.path.join(data,'plugin.video.umbrella','settings.xml'),'w').close()
            helper=os.path.join(data,'plugin.video.themoviedb.helper')
            for sub,name in (('players','ios.umbrella.json'),('players','keep.json'),('reconfigured_players','autogen.plugin.video.umbrella.json')):
                os.makedirs(os.path.join(helper,sub),exist_ok=True);open(os.path.join(helper,sub,name),'w').close()
            self.assertEqual(r.remove_once(Rpc(()),state,lambda t:None,addons,data),'removed')
            self.assertEqual(os.listdir(addons),[]);self.assertFalse(os.path.exists(os.path.join(data,'plugin.video.umbrella')))
            self.assertEqual(os.listdir(os.path.join(helper,'players')),['keep.json'])       # a player of anything else stays
            self.assertEqual(os.listdir(os.path.join(helper,'reconfigured_players')),[])
    def test_nothing_is_touched_until_the_keys_are_saved(self):
        import os
        with tempfile.TemporaryDirectory() as root:
            addons=os.path.join(root,'addons');state=os.path.join(root,'state')
            os.makedirs(os.path.join(addons,'plugin.video.umbrella'));lines=[]
            self.assertEqual(r.remove_once(Rpc(()),state,lines.append,addons,root,safe=lambda:False),'waiting')
            self.assertTrue(os.path.isdir(os.path.join(addons,'plugin.video.umbrella')))
            self.assertFalse(os.path.exists(os.path.join(state,r.REMOVED_MARKER)))            # it asks again next launch
            def boom():raise RuntimeError('x')
            self.assertEqual(r.remove_once(Rpc(()),state,lines.append,addons,root,safe=boom),'waiting')
            self.assertEqual(r.remove_once(Rpc(()),state,lines.append,addons,root,safe=lambda:True),'removed')
            self.assertFalse(os.path.isdir(os.path.join(addons,'plugin.video.umbrella')))
    def test_nothing_installed_still_marks_it_done_and_never_raises(self):
        with tempfile.TemporaryDirectory() as root:
            def boom(method,params):raise RuntimeError('x')
            self.assertEqual(r.remove_once(boom,root+'/s',lambda t:None,root+'/none',root+'/data'),'removed')
            self.assertEqual(r.remove_once(boom,'',print,root,root),'skipped')
    def test_jet_framework_and_the_other_players_are_never_removed(self):
        for keep in ('jetextractors','elementum','bootstrap','themoviedb','kodi.ios'):self.assertFalse(any(keep in a for a in r.RETIRED+r.LEFTOVERS))


class YouTubeStays(unittest.TestCase):
    """Every app brings YouTube for the trailers (Sir: Windows 2026-12-23, the phones 2026-12-28); its old variant still goes."""
    def test_no_platform_removes_it_or_switches_it_off(self):
        import os, tempfile
        from unittest import mock
        import retired_addons as r
        for windows in (True, False):
            calls = []
            with tempfile.TemporaryDirectory() as t:
                folder = os.path.join(t, 'addons', 'plugin.video.youtube')
                os.makedirs(folder)
                os.makedirs(folder + '.fusion')
                with mock.patch.object(r, 'windows', lambda: windows):
                    r.remove_once(lambda *a: calls.append(a) or {}, os.path.join(t, 'marks'), lambda text: None, os.path.join(t, 'addons'), os.path.join(t, 'data'))
                self.assertTrue(os.path.isdir(folder))
                self.assertFalse(os.path.isdir(folder + '.fusion'))
                self.assertEqual([a[1]['addonid'] for a in calls if len(a) > 1 and 'addonid' in a[1]], ['plugin.video.youtube.fusion'])


if __name__=='__main__':unittest.main()
